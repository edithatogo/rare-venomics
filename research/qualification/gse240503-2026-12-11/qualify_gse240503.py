"""Source-only GSE240503 workbook and metadata checks; no response calculations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def soft(path: Path, prefix: str) -> list[dict[str, list[str]]]:
    records = []
    current = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("^" + prefix + " = "):
            current = {"accession": [line.split(" = ", 1)[1]]}
            records.append(current)
        elif line.startswith("!") and current is not None:
            key, value = line[1:].split(" = ", 1)
            current.setdefault(key, []).append(value)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--series-file", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo_root / "scripts"))
    from lysosomal_workbook_design import iter_rows, prepare

    acquisition = json.loads((args.source_root / "retrieval.json").read_text())
    originals = []
    for item in acquisition["objects"]:
        path = args.source_root / item["file"]
        assert path.stat().st_size == item["bytes"] and sha256(path) == item["sha256"]
        originals.append({key: item[key] for key in ("file", "source_url", "bytes", "sha256")})
    assert args.series_file.stat().st_size == 12956
    assert sha256(args.series_file) == "e6ce2cc45a94928b405493284878493f5cccb1a16595aca928beef34d2f1e6fc"
    originals.append(
        {
            "file": args.series_file.name,
            "source_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503&targ=self&form=text&view=full",
            "bytes": args.series_file.stat().st_size,
            "sha256": sha256(args.series_file),
        }
    )
    records = soft(args.source_root / "GSE240503_gsm_2026-12-11.txt", "SAMPLE")
    series = soft(args.series_file, "SERIES")
    assert len(series) == 1 and series[0]["accession"] == ["GSE240503"]
    accessions = [record["accession"][0] for record in records]
    assert len(accessions) == len(set(accessions)) == 187
    assert set(accessions) == set(series[0]["Series_sample_id"])
    descriptions = []
    people = defaultdict(set)
    visits = defaultdict(set)
    cells = Counter()
    group_times = defaultdict(Counter)
    filename_prefixes = defaultdict(Counter)
    facts = defaultdict(Counter)
    biosamples = set()
    experiments = set()
    description_person_time_matches = 0
    time_codes = defaultdict(set)
    group_time_codes = defaultdict(lambda: defaultdict(set))
    for record in records:
        characteristics = dict(item.split(": ", 1) for item in record["Sample_characteristics_ch1"])
        title = record["Sample_title"][0]
        match = re.fullmatch(r"(.+) at (.+)", title)
        assert match and match[2] == characteristics["time"]
        person, visit = match.groups()
        group = characteristics["disease state"]
        people[group].add(person)
        visits[(group, person)].add(visit)
        cells[(person, visit)] += 1
        group_times[group][visit] += 1
        names = [name for name in record["Sample_description"] if name != "column name description"]
        assert len(names) == 1
        name = names[0]
        descriptions.append(name)
        prefix = name.split("_", 1)[0]
        filename_prefixes[prefix][group] += 1
        decoded = re.fullmatch(r"[^_]+_([A-Z]\d+)T(\d+)Th2_.+", name)
        assert decoded and person == "LIHDII" + decoded[1]
        time_codes[decoded[2]].add(visit)
        group_time_codes[group][decoded[2]].add(visit)
        description_person_time_matches += 1
        for field in ("organism", "platform_id", "instrument_model", "molecule", "library_selection", "library_source", "library_strategy"):
            key = "Sample_" + field + ("_ch1" if field in ("organism", "molecule") else "")
            facts[field][record[key][0]] += 1
        for key, value in characteristics.items():
            if key not in ("time", "disease state"):
                facts[key][value] += 1
        for relation in record["Sample_relation"]:
            if relation.startswith("BioSample:"):
                biosamples.add(relation.rsplit("/", 1)[1])
            if relation.startswith("SRA:"):
                experiments.add(relation.rsplit("=", 1)[1])
    assert len(descriptions) == len(set(descriptions)) == 187
    assert all(count == 1 for count in cells.values())
    assert len(biosamples) == len(experiments) == 187
    workbook = args.source_root / "GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx"
    with zipfile.ZipFile(workbook) as book:
        assert book.testzip() is None
        sheets, strings = prepare(book)
        assert set(sheets) == {"SYSTACT_Th2_RNAseq_preprocessed"}
        iterator = iter_rows(book, sheets["SYSTACT_Th2_RNAseq_preprocessed"], strings)
        number, header = next(iterator)
        assert number == 1 and len(header) == 188 and header[1] == ("text", "Gene symbol", None)
        columns = [header[i][1] for i in range(2, 189)]
        assert len(set(columns)) == 187 and set(columns) == set(descriptions)
        assert all(header[i][0] == "text" and header[i][2] is None for i in range(1, 189))
        row_count = 0
        features = set()
        numeric_count = negative = zero = positive = noninteger = 0
        minimum = maximum = None
        first_key = last_key = None
        for number, row in iterator:
            assert number == row_count + 2 and set(row) == set(range(1, 189))
            assert row[1][0] == "text" and row[1][2] is None
            key = row[1][1]
            assert key and key.strip() == key and key not in features
            features.add(key)
            if first_key is None:
                first_key = key
            last_key = key
            for column in range(2, 189):
                kind, token, formula = row[column]
                assert kind == "n" and token is not None and formula is None
                value = Decimal(token)
                assert value.is_finite()
                numeric_count += 1
                negative += value < 0
                zero += value == 0
                positive += value > 0
                noninteger += value != value.to_integral_value()
                minimum = value if minimum is None or value < minimum else minimum
                maximum = value if maximum is None or value > maximum else maximum
            row_count += 1
        assert numeric_count == row_count * 187
        structure = {
            "zip_crc_passed": True,
            "zip_member_count": len(book.infolist()),
            "zip_expanded_bytes": sum(item.file_size for item in book.infolist()),
            "sheets": list(sheets),
            "header_row": 1,
            "identifier_column_header": "Gene symbol",
            "sample_columns": len(columns),
            "feature_rows": row_count,
            "unique_feature_keys": len(features),
            "complete_finite_numeric_cells": numeric_count,
            "negative_numeric_cells": negative,
            "zero_numeric_cells": zero,
            "positive_numeric_cells": positive,
            "noninteger_numeric_cells": noninteger,
            "numeric_minimum": str(minimum),
            "numeric_maximum": str(maximum),
            "missing_or_nonfinite_cells": 0,
            "duplicate_feature_keys": 0,
            "formula_cells": 0,
            "all_sample_headers_exactly_match_GEO_description": True,
            "sample_header_order_matches_GEO_record_order": columns == descriptions,
            "first_feature_key": first_key,
            "last_feature_key": last_key,
        }
    paper = ET.parse(args.source_root / "PMC11599746.xml").getroot()
    license_text = " ".join(next(paper.iter("license")).itertext())
    assert "Creative Commons Attribution 4.0" in license_text
    supplements = []
    seen_supplements = set()
    for node in paper.iter("supplementary-material"):
        for element in node.iter():
            href = element.get("{http://www.w3.org/1999/xlink}href")
            if href and href not in seen_supplements:
                seen_supplements.add(href)
                supplements.append({"label": " ".join(node.itertext()), "source_xml_href": href, "acquired_in_this_check": False})
    groups = {
        group: {
            "source_labelled_donors": len(donors),
            "assays": sum(group_times[group].values()),
            "timepoint_counts": dict(sorted(group_times[group].items())),
            "visit_count_distribution": dict(sorted(Counter(len(visits[(group, person)]) for person in donors).items())),
        }
        for group, donors in sorted(people.items())
    }
    result = {
        "schema_version": 1,
        "date": "2026-12-11",
        "source": "GSE240503",
        "scope": "Original-source acquisition and workbook/metadata qualification only; no new design admission or effects.",
        "scientific_admission": False,
        "new_effects_computed": False,
        "originals_unchanged_and_hash_verified": True,
        "original_objects": originals,
        "workbook": structure,
        "identity": {
            "GEO_samples": len(records),
            "series_sample_set_equals_GSM_set": True,
            "unique_BioSample_accessions": len(biosamples),
            "unique_SRA_experiment_accessions": len(experiments),
            "source_labelled_donors": sum(len(donors) for donors in people.values()),
            "source_title_description_donor_matches": description_person_time_matches,
            "time_code_to_declared_time": {key: sorted(value) for key, value in sorted(time_codes.items())},
            "group_time_code_to_declared_time": {
                group: {code: sorted(values) for code, values in sorted(codes.items())}
                for group, codes in sorted(group_time_codes.items())
            },
            "time_code_caution": "Filename T codes are visit indices, not a universal elapsed-time scale. For example, T1 is 8h in venom-allergic/healthy groups and 24h in the pollen-allergic group. Use the exact source-declared time with group context.",
            "duplicate_donor_time_cells": 0,
            "donor_evidence": "Exact repeated source title labels, corroborated by filename donor components. These are source-reported identities, not genetic unrelatedness evidence.",
            "groups": groups,
            "declared_assay_facts": {key: dict(value) for key, value in sorted(facts.items())},
        },
        "processing": {
            "source_declared_pipeline": ["FastQC 0.11.7", "Rsubread 1.32.4 and hg38 gene counts", "low/zero-expression filtering with edgeR 3.24.3", "TMM normalisation", "voom transformation", "limma 3.38.3 analysis in the original study"],
            "source_file_description": "GEO describes normalized read counts; paper and GSM protocols describe voom-transformed normalized data.",
            "measurement_caution": "Observed negative, noninteger numeric values exclude a raw-count interpretation. They are compatible with transformed expression, but exact export stage, units and voom weights are not established by the workbook label alone. Do not apply a count model or a second logarithm from this receipt.",
            "present_work": "No renormalisation, filtering, expression effects, tests or model fitting.",
        },
        "batch": {
            "explicit_batch_field_in_GSM": False,
            "filename_prefix_distinct_count": len(filename_prefixes),
            "filename_prefix_sample_count_distribution": dict(sorted(Counter(sum(group_counts.values()) for group_counts in filename_prefixes.values()).items())),
            "prefixes_containing_multiple_disease_groups": sum(len(counts) > 1 for counts in filename_prefixes.values()),
            "interpretation": "Twenty raw-filename leading tokens are candidates for sequencing-run/flowcell provenance only. No unverified token-to-batch equivalence or complete extraction/library batch assignment is asserted. The paper describes batch-coloured PCA, not a deposited sample-level batch map.",
        },
        "paper_vs_assay_subset": {
            "paper_total_people": 44,
            "paper_group_people": {"Healthy controls": 10, "Venom allergy patients": 18, "Pollen allergy patients": 16},
            "assay_subset_people": 38,
            "paper_missingness_explanation": "The paper states that the first three venom-allergic participants were not used for RNA-seq because of sorting issues, other samples were mainly lost through extraction failures, and one sample was excluded for missing CD127 staining. These general explanations do not individually resolve all absent donor/visit cells.",
            "detailed_missingness_map": "Not inferred; source-data supplement remains a locator for subsequent source-only review.",
        },
        "supplement_locators": supplements,
        "rights": {
            "paper_XML": {"license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/", "evidence": "Explicit license text in exact PMC11599746 XML; third-party credit-line exceptions preserved.", "attribution": "Pogorelov and colleagues, Nature Communications 2024, DOI 10.1038/s41467-024-54684-2."},
            "GEO_workbook_and_metadata": {"basis": "Public NCBI molecular-database redistribution basis and attribution, consistent with the received project source policy. No accession-specific Creative Commons licence is asserted.", "source_url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503"},
            "other_modalities": "Paper states raw CyTOF FCS access is restricted to academic non-commercial research through a request route. Public RNA-seq acquisition does not grant access or redistribution rights for that restricted material.",
        },
        "privacy": "This aggregate qualification exports no participant-labelled derived table. All original files remain unchanged. No cross-study participant linkage is inferred.",
        "qualifier": {"file": Path(__file__).name, "sha256": sha256(Path(__file__)), "reused_helpers": {name: sha256(args.repo_root / "scripts" / name) for name in ("lysosomal_workbook_design.py", "lysosomal_workbook_structure.py")}},
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "passed", "features": row_count, "sample_columns": 187, "numeric_cells": numeric_count, "donors": 38, "output": str(args.output)}))


if __name__ == "__main__":
    main()
