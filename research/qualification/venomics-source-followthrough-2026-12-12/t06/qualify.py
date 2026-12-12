"""Source-only GSE240503 supplement fidelity and categorical-design audit.

No biological effects, participant-level outputs, inferred person matches or
third-party script execution. Reuses the received bounded OOXML and rank helpers.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

HELPERS = {
    "research/qualification/gse240503-2026-12-11/qualify_gse240503.py": "fa6dc90fec8bf8e1fdbf705ef80dbf2635c6e0e147d74450a2ea49b73e64b68a",
    "scripts/lysosomal_workbook_design.py": "8b293d18b1a255bb9094bdcafc12cea9081d16945188878d602a3a3db53ea283",
    "scripts/lysosomal_workbook_structure.py": "60ac73dc82996aa21ed2e9db371d116760d01cd2792170deddfcab4b43df63da",
    "scripts/post_qc_design.py": "b9bbad7e63a77db15f498d73ea1cc3ecadfe8b654e2c7c140ec0b40f478d78d9",
}
GROUPS = {"Venom allergy patients": "VAP", "Healthy controls": "HC", "Pollen allergy patients": "PAP"}
TIMES = {"0": "0h", "0h": "0h", "8h": "8h", "day1": "24h", "day7": "D7", "week2": "2W", "week6": "6W", "week12": "12W"}
MAIN_PANELS = (
    ("Figure 4", "CD40LG", "VAP", "DV", "DY"),
    ("Figure 4", "IL10RA", "VAP", "EE", "EH"),
    ("Figure 4", "IL10RA", "HC", "EL", "ER"),
    ("Figure 5", "SOCS3", "VAP", "AL", "AO"),
    ("Figure 5", "SOCS3", "HC", "AS", "AY"),
    ("Figure 5", "S1PR1", "VAP", "BC", "BF"),
    ("Figure 5", "S1PR1", "HC", "BJ", "BP"),
    ("Figure 5", "BCL3", "VAP", "BT", "BW"),
    ("Figure 5", "BCL3", "HC", "CA", "CG"),
)
SUPPLEMENT_PANELS = (
    (3, "NR1D1", "VAP", 4), (11, "PER3", "HC", 7),
    (20, "JAK1", "VAP", 4), (27, "JAK1", "HC", 7),
    (36, "STAT3", "VAP", 4), (42, "CCR7", "VAP", 4),
    (49, "SLC29A1", "VAP", 4), (55, "PIM3", "VAP", 4),
    (61, "PIM2", "VAP", 4), (67, "OSM", "VAP", 4),
    (73, "TTLL12", "VAP", 2), (77, "MYC", "VAP", 4),
    (83, "DUSP7", "VAP", 2), (87, "MAPKAPK3", "VAP", 2),
    (91, "IER3", "VAP", 3), (96, "FGF18", "VAP", 4),
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_helpers(repo):
    for relative, expected in HELPERS.items():
        if sha256(repo / relative) != expected:
            raise ValueError("received helper identity changed")
    sys.path.insert(0, str(repo / "scripts"))
    from lysosomal_workbook_design import iter_rows, prepare
    from post_qc_design import rank

    path = repo / next(iter(HELPERS))
    spec = importlib.util.spec_from_file_location("received_source_qualifier", path)
    if spec is None or spec.loader is None:
        raise ValueError("received source qualifier unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return iter_rows, prepare, rank, module.soft


def column(name):
    value = 0
    for letter in name:
        value = 26 * value + ord(letter) - ord("A") + 1
    return value


def numeric(values):
    result = []
    for kind, token, formula in values:
        if formula is not None:
            raise ValueError("unexpected source formula")
        if token is None:
            continue
        if kind != "n":
            raise ValueError("unexpected populated nonnumeric measurement")
        value = Decimal(token)
        if not value.is_finite():
            raise ValueError("nonfinite source measurement")
        result.append(value)
    return result


def compare_multisets(left, right):
    """Compare source values only; sorted order supplies no person correspondence."""
    left, right = sorted(left), sorted(right)
    equal_count = len(left) == len(right)
    rounded = lambda values: [v.quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN) for v in values]
    return {
        "source_cells": len(left), "GEO_cells": len(right),
        "decimal_multiset_equal": left == right,
        "six_decimal_multiset_equal": rounded(left) == rounded(right),
        "maximum_absolute_sorted_difference": str(max((abs(a - b) for a, b in zip(left, right, strict=True)), default=Decimal(0))) if equal_count else None,
    }


def metadata_records(path, soft):
    result = []
    for record in soft(path, "SAMPLE"):
        characteristics = dict(v.split(": ", 1) for v in record["Sample_characteristics_ch1"])
        person, visit = record["Sample_title"][0].split(" at ")
        names = [v for v in record["Sample_description"] if v != "column name description"]
        if len(names) != 1 or visit != characteristics["time"]:
            raise ValueError("source metadata conflict")
        name = names[0]
        decoded = re.fullmatch(r"[^_]+_([A-Z]\d+)T(\d+)Th2_.+", name)
        if decoded is None or person != "LIHDII" + decoded[1]:
            raise ValueError("title and filename donor labels disagree")
        result.append({"name": name, "person": person, "time": visit, "group": GROUPS[characteristics["disease state"]], "batch": name.split("_", 1)[0]})
    if len(result) != 187 or len({r["name"] for r in result}) != 187 or len({(r["person"], r["time"]) for r in result}) != 187:
        raise ValueError("source assay family changed")
    return result


def design_audit(rows, rank):
    output = []
    for group in ("VAP", "HC", "PAP"):
        selected = [r for r in rows if r["group"] == group]
        people = sorted({r["person"] for r in selected})
        batches = sorted({r["batch"] for r in selected})
        times = sorted({r["time"] for r in selected})
        if times[0] != "0h":
            raise ValueError("baseline unavailable")
        nuisance = [[int(r["person"] == p) for p in people] for r in selected]
        time_columns = [[int(r["time"] == t) for t in times[1:]] for r in selected]
        basic = [a + b for a, b in zip(nuisance, time_columns, strict=True)]
        batched = [a + [int(r["batch"] == b) for b in batches[1:]] for a, r in zip(nuisance, selected, strict=True)]
        full = [a + b for a, b in zip(batched, time_columns, strict=True)]
        full_rank = rank(full)
        pairs = []
        slots = {(r["person"], r["time"]): r for r in selected}
        for i, time in enumerate(times[1:]):
            matched = [(slots[(p, "0h")], slots[(p, time)]) for p in people if (p, time) in slots]
            contrast = [0] * len(full[0])
            contrast[len(people) + len(batches) - 1 + i] = 1
            pairs.append({"visit": time, "complete_pairs": len(matched), "pairs_sharing_author_batch": sum(a["batch"] == b["batch"] for a, b in matched), "contrast_estimable_with_person_and_author_batch": rank(full + [contrast]) == full_rank})
        by_person = defaultdict(set)
        by_batch = defaultdict(Counter)
        for row in selected:
            by_person[row["person"]].add(row["batch"])
            by_batch[row["batch"]][row["time"]] += 1
        patterns = Counter(tuple(counts[t] for t in times) for counts in by_batch.values())
        direct_aliases = []
        for time in times[1:]:
            containing = [counts for counts in by_batch.values() if counts[time]]
            exclusive = [counts for counts in containing if set(counts) == {time}]
            direct_aliases.append({
                "time": time,
                "batches_containing_time": len(containing),
                "batches_exclusive_to_time": len(exclusive),
                "time_indicator_equals_sum_of_exclusive_batch_indicators": len(containing) == len(exclusive),
            })
        output.append({
            "group": group, "assays": len(selected), "source_labelled_people": len(people), "author_batches": len(batches),
            "per_person_batch_count_distribution": dict(sorted(Counter(len(v) for v in by_person.values()).items())),
            "pairs": pairs,
            "person_plus_time": {"columns": len(basic[0]), "rank": rank(basic), "residual_df": len(selected) - rank(basic)},
            "person_plus_author_batch_plus_time": {"columns": len(full[0]), "rank": full_rank, "nuisance_rank": rank(batched), "residual_df": len(selected) - full_rank},
            "batch_cross_tab": {"times": times, "patterns": [{"assays_by_time": list(pattern), "number_of_author_batches": count} for pattern, count in sorted(patterns.items())], "privacy": "Pattern counts only; no donor, assay or batch-token identifiers."},
            "direct_alias_checks": direct_aliases,
        })
    return output


def audit(source_root, repo):
    iter_rows, prepare, rank, soft = load_helpers(repo)
    source_register = Path(__file__).with_name("source-objects.json")
    sources = json.loads(source_register.read_text())["objects"]
    for source in sources:
        path = source_root / source["name"]
        if path.stat().st_size != source["bytes"] or sha256(path) != source["sha256"]:
            raise ValueError("source size or SHA256 differs")
        if source.get("provider_md5") and hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest() != source["provider_md5"]:
            raise ValueError("provider transport MD5 differs")
    with zipfile.ZipFile(source_root / "41467_2024_54684_MOESM4_ESM.xlsx") as book:
        if book.testzip() is not None:
            raise ValueError("source workbook CRC failed")
        targets, strings = prepare(book)
        sheets = {name: dict(iter_rows(book, target, strings)) for name, target in targets.items()}
        structure = {"zip_members": len(book.infolist()), "zip_expanded_bytes": sum(v.file_size for v in book.infolist()), "sheets": [{"name": name, "nonempty_rows": len(rows), "populated_cells": sum(len(row) for row in rows.values()), "formula_cells": sum(cell[2] is not None for row in rows.values() for cell in row.values())} for name, rows in sheets.items()]}
    panels = []
    for sheet, gene, group, first, last in MAIN_PANELS:
        for c in range(column(first), column(last) + 1):
            values = [row[c] for r, row in sheets[sheet].items() if 3 <= r <= (20 if group == "VAP" else 12) and c in row]
            panels.append((sheet, gene, group, TIMES[sheets[sheet][2][c][1]], numeric(values)))
    sheet = "Supplementary Fig.7"
    for start, gene, group, count in SUPPLEMENT_PANELS:
        for number in range(start, start + count):
            row = sheets[sheet][number]
            panels.append((sheet, gene, group, TIMES[row[5][1]], numeric([v for c, v in row.items() if c > 5])))
    metadata = metadata_records(source_root / "GSE240503-gsm.txt", soft)
    by_name = {row["name"]: row for row in metadata}
    genes = {gene for _, gene, _, _, _ in panels}
    matrix_name = "GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx"
    with zipfile.ZipFile(source_root / matrix_name) as book:
        if book.testzip() is not None:
            raise ValueError("GEO workbook CRC failed")
        targets, strings = prepare(book)
        iterator = iter_rows(book, targets["SYSTACT_Th2_RNAseq_preprocessed"], strings)
        _, header = next(iterator)
        names = {c: cell[1] for c, cell in header.items() if c > 1}
        if len(names) != 187 or set(names.values()) != by_name.keys():
            raise ValueError("GEO sample axis changed")
        matrix = {row[1][1]: {c: numeric([v])[0] for c, v in row.items() if c > 1} for _, row in iterator if row[1][1] in genes}
    if matrix.keys() != genes:
        raise ValueError("published gene panel absent from GEO")
    comparisons = []
    for sheet, gene, group, time, values in panels:
        actual = [value for c, value in matrix[gene].items() if by_name[names[c]]["group"] == group and by_name[names[c]]["time"] == time]
        comparisons.append({"sheet": sheet, "gene": gene, "group": group, "time": time, **compare_multisets(values, actual)})
    anonymous_qc = {label: len(numeric([row[column(c)] for number, row in sheets["Supplementary Fig. 6"].items() if number >= 2 and column(c) in row])) for label, c in (("RIN", "C"), ("RNA_concentration", "D"), ("read_count", "I"))}
    return {
        "schema_version": 1, "date": "2026-12-12", "timezone": "Australia/Brisbane", "source": "GSE240503",
        "scope": "Supplement source fidelity and metadata-only categorical design qualification; no new biological effects or scientific admission.",
        "scientific_admission": False, "new_effects_computed": False, "participant_mapping_exported": False,
        "input_register_sha256": sha256(source_register), "qualifier_sha256": sha256(Path(__file__)), "received_helpers": HELPERS,
        "source_objects_verified": len(sources), "supplement_workbook": structure,
        "anonymous_source_QC_counts": anonymous_qc,
        "cell_correspondence": {"method": "Compare sorted decimal value multisets within each original gene/group/time panel; no participant correspondence is inferred. Six-decimal rounding is an additional diagnostic, never source mutation or a biological acceptance tolerance.", "published_genes": len(genes), "panels_by_gene_and_group": len(MAIN_PANELS) + len(SUPPLEMENT_PANELS), "panel_time_families": len(comparisons), "source_cells": sum(r["source_cells"] for r in comparisons), "exact_families": sum(r["decimal_multiset_equal"] for r in comparisons), "six_decimal_equal_families": sum(r["six_decimal_multiset_equal"] for r in comparisons), "different_count_families": sum(r["source_cells"] != r["GEO_cells"] for r in comparisons), "families": comparisons},
        "author_batch_design": design_audit(metadata, rank),
        "limits": ["Anonymous QC and figure rows supply no verified assay IDs, missingness reasons or participant-sex join.", "Exact exported workspace, full-family gene mapping, raw counts, library sizes and voom weights remain unbound.", "Author sequencing-filename batches are not extraction/library-preparation batch assignments.", "Algebraic estimability is not source measurement, technical-QC or causal acceptance.", "All historical freezes, results and source receipts remain unchanged."],
    }


def self_test(repo):
    _, _, rank, _ = load_helpers(repo)
    independent = [[1, 0], [1, 1], [1, 0], [1, 1]]
    confounded = [[1, 0, 0], [1, 1, 1]]
    if rank(independent + [[0, 1]]) != rank(independent) or rank(confounded + [[0, 0, 1]]) == rank(confounded):
        raise AssertionError("estimability canary failed")
    exact = compare_multisets([Decimal("-2.5"), Decimal("1.25")], [Decimal("1.25"), Decimal("-2.5")])
    missing = compare_multisets([Decimal("1")], [Decimal("1"), Decimal("2")])
    rounded = compare_multisets([Decimal("1.123456")], [Decimal("1.1234561")])
    if not exact["decimal_multiset_equal"] or missing["maximum_absolute_sorted_difference"] is not None or rounded["decimal_multiset_equal"] or not rounded["six_decimal_multiset_equal"]:
        raise AssertionError("source fidelity canary failed")
    return {"status": "passed", "estimability_controls": 2, "source_fidelity_controls": 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(self_test(args.repo_root)))
        return
    if args.source_root is None or args.output is None:
        parser.error("--source-root and --output are required")
    result = audit(args.source_root, args.repo_root)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"status": "source_audit_completed", "source_objects": result["source_objects_verified"], "panel_time_families": result["cell_correspondence"]["panel_time_families"], "scientific_admission": False}))


if __name__ == "__main__":
    main()
