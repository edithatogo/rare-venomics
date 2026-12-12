"""Audit exact mitochondrial record identities and annotations, without inference."""

import argparse
import hashlib
import importlib.util
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECEIVER = HERE.parents[1] / "venomics-source-followthrough-2026-12-12/v02/qualify.py"
RECEIVER_SHA256 = "9c0d3fa547247051fed52fca596ae346f44e987391f87aea5689b4de1bff678e"
CURRENT = (
    "PV987722.1",
    "PV987723.2",
    "PV987724.1",
    "PV987725.1",
    "PV987726.1",
    "PV987727.1",
    "PV987728.2",
    "PV987729.2",
)
REVISED = ("PV987723", "PV987728", "PV987729")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_inputs(directory):
    inventory = json.loads((HERE / "sources.json").read_text())
    result = {}
    for row in inventory["sources"]:
        name = row["name"]
        if name in result or Path(name).name != name:
            raise ValueError("duplicate or unsafe source name")
        raw = (directory / name).read_bytes()
        if len(raw) != row["bytes"] or digest(raw) != row["sha256"]:
            raise ValueError(f"source identity differs: {name}")
        result[name] = raw
    return result


def previous_receiver():
    if digest(RECEIVER.read_bytes()) != RECEIVER_SHA256:
        raise ValueError("frozen source receiver changed")
    spec = importlib.util.spec_from_file_location("previous_v02_receiver", RECEIVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reverse_complement(sequence):
    if not sequence or not re.fullmatch("[acgt]+", sequence):
        raise ValueError("this bounded audit requires nonempty unambiguous DNA")
    return sequence.translate(str.maketrans("acgt", "tgca"))[::-1]


def location_parts(location, length):
    match = re.fullmatch(r"(complement\()?([<>]?)(\d+)\.\.([<>]?)(\d+)(\))?", location)
    if not match or bool(match[1]) != bool(match[6]):
        raise ValueError("unsupported feature location")
    start, end = int(match[3]), int(match[5])
    if not 1 <= start <= end <= length:
        raise ValueError("feature lies outside sequence")
    return start, end, bool(match[1]), match[2], match[4]


def reversed_location(location, length):
    start, end, minus, left, right = location_parts(location, length)
    flip = {"<": ">", ">": "<", "": ""}
    new = f"{flip[right]}{length + 1 - end}..{flip[left]}{length + 1 - start}"
    return new if minus else f"complement({new})"


def features(record, length):
    section = record.split("\nFEATURES", 1)[1].split("\nORIGIN", 1)[0]
    starts = list(re.finditer(r"^     (\S+)\s+([^\n]+)", section, re.MULTILINE))
    result = []
    for i, match in enumerate(starts):
        kind, location = match[1], match[2].strip()
        if kind not in {"source", "gene", "CDS", "rRNA", "tRNA"}:
            raise ValueError("unexpected feature kind")
        start, end, _, _, _ = location_parts(location, length)
        stop = starts[i + 1].start() if i + 1 < len(starts) else len(section)
        block = section[match.end() : stop]
        qualifiers = re.findall(r'/([a-z_]+)=("[^"]*"|[^\s]+)', block)
        selected = {}
        for key, value in qualifiers:
            value = " ".join(value.strip('"').split())
            if key in {"gene", "product", "protein_id", "codon_start", "transl_table", "mol_type"}:
                if key in selected:
                    raise ValueError("duplicate selected feature qualifier")
                selected[key] = value
            elif key == "translation":
                amino = value.replace(" ", "")
                selected["source_translation_length"] = len(amino)
                selected["source_translation_sha256"] = digest(amino.encode())
        result.append({"kind": kind, "location": location, "span_bp": end - start + 1, **selected})
    if not result or result[0]["kind"] != "source":
        raise ValueError("missing first source feature")
    return result


def records(raw, expected, receiver):
    # Reuse the frozen receiver's record, alphabet, version and length checks.
    projected = receiver.genbank_projection(raw, expected)
    result = {}
    for record in raw.decode().split("//")[:-1]:
        version = re.search(r"^VERSION\s+(\S+)", record, re.MULTILINE)[1]
        sequence = re.sub(r"[\s0-9]", "", record.split("\nORIGIN")[1]).lower()
        reverse_complement(sequence)
        row = projected[version]
        if digest(sequence.encode()) != row["sequence_sha256_lowercase_bases"]:
            raise ValueError("receiver and audit sequence extraction disagree")
        result[version] = {
            **row,
            "at_bases": sequence.count("a") + sequence.count("t"),
            "features": features(record, len(sequence)),
            "dblink_present": bool(re.search(r"^DBLINK\s", record, re.MULTILINE)),
            "sequence": sequence,
        }
    return result


def pair_audit(old, new):
    sequence, current = old["sequence"], new["sequence"]
    mapped = []
    for feature in old["features"]:
        if feature["kind"] not in {"CDS", "rRNA", "tRNA"}:
            continue
        matches = [
            f
            for f in new["features"]
            if f["kind"] == feature["kind"] and f.get("gene") == feature.get("gene")
        ]
        if len(matches) != 1:
            raise ValueError("feature correspondence is not unique")
        found = matches[0]
        expected = reversed_location(feature["location"], len(sequence))
        mapped.append(
            {
                "gene_label": feature.get("gene"),
                "kind": feature["kind"],
                "old_location": feature["location"],
                "expected_after_orientation_reversal": expected,
                "current_location": found["location"],
                "coordinate_transform_only": expected == found["location"],
                "old_span_bp": feature["span_bp"],
                "current_span_bp": found["span_bp"],
                "old_protein_id": feature.get("protein_id"),
                "current_protein_id": found.get("protein_id"),
                "source_translation_unchanged": (
                    feature["source_translation_sha256"] == found.get("source_translation_sha256")
                    if "source_translation_sha256" in feature
                    else None
                ),
            }
        )
    return {
        "historical_version": old["version"],
        "current_version": new["version"],
        "length_bp": len(sequence),
        "same_orientation_equal": sequence == current,
        "reverse_complement_equal": reverse_complement(sequence) == current,
        "plain_reversal_equal": sequence[::-1] == current,
        "reverse_complement_sha256": digest(reverse_complement(sequence).encode()),
        "current_sequence_sha256": digest(current.encode()),
        "features": mapped,
    }


def terminal_and_window_audit(sequence, cds_start, cds_end, width, target_at):
    if not 1 <= cds_start <= cds_end <= len(sequence) or not 1 <= width <= len(sequence):
        raise ValueError("invalid bounded window or CDS")

    def at_percent(q):
        return 100 * (q.count("a") + q.count("t")) / len(q)

    direct = [n for n in range(1, len(sequence) // 2 + 1) if sequence[:n] == sequence[-n:]]
    inverted = [
        n
        for n in range(1, len(sequence) // 2 + 1)
        if sequence[:n] == reverse_complement(sequence[-n:])
    ]
    matches, containing, both = 0, [], 0
    for offset in range(len(sequence) - width + 1):
        rate = at_percent(sequence[offset : offset + width])
        match = round(rate, 1) == target_at
        matches += match
        if offset + 1 <= cds_start and offset + width >= cds_end:
            containing.append(rate)
            both += match
    if not containing:
        raise ValueError("no full-CDS window in selected scope")
    return {
        "scope": "exact boundary-anchored nonoverlapping terminal matches; no imperfect/internal-repeat search",
        "maximum_exact_terminal_direct_repeat_bp": max(direct, default=0),
        "maximum_exact_terminal_inverted_repeat_bp": max(inverted, default=0),
        "cds_span_bp": cds_end - cds_start + 1,
        "cds_at_percent": at_percent(sequence[cds_start - 1 : cds_end]),
        "candidate_window_bp": width,
        "article_at_percent": target_at,
        "all_windows_matching_article_at_to_one_decimal": matches,
        "windows_containing_complete_annotated_cds": len(containing),
        "full_cds_window_at_percent_min": min(containing),
        "full_cds_window_at_percent_max": max(containing),
        "full_cds_windows_matching_article_at_to_one_decimal": both,
        "paper_sequence_identified": False,
    }


def specimen_audit(raw, genbank_records):
    sample = ET.fromstring(raw["biosample.xml"]).find("BioSample")
    sra = ET.fromstring(raw["sra.xml"])
    run = sra.find(".//RUN")
    experiment = sra.find(".//EXPERIMENT")
    deposited_sample = sra.find(".//SAMPLE")
    attrs = {e.attrib["attribute_name"]: e.text for e in sample.findall("./Attributes/Attribute")}
    name = sample.find("./Ids/Id[@db_label='Sample name']").text
    accession = sample.attrib["accession"]
    if (
        accession != "SAMN49478967"
        or name != "MJU-CUB-1"
        or deposited_sample.attrib["alias"] != name
    ):
        raise ValueError("unexpected or conflicting sample identity")
    if run.attrib["accession"] != "SRR34067441" or experiment.attrib["accession"] != "SRX29262482":
        raise ValueError("unexpected run/experiment")
    for node in [experiment.find("./DESIGN/SAMPLE_DESCRIPTOR"), deposited_sample]:
        if (
            node.attrib["accession"] != "SRS25522739"
            or node.find("./IDENTIFIERS/EXTERNAL_ID[@namespace='BioSample']").text != accession
        ):
            raise ValueError("broken sample cross-reference")
    project = experiment.find("./STUDY_REF/IDENTIFIERS/EXTERNAL_ID[@namespace='BioProject']").text
    if project != "PRJNA1279356":
        raise ValueError("unexpected project")
    enas = ET.fromstring(raw["ena-sample.xml"]).find("SAMPLE")
    enae = ET.fromstring(raw["ena-experiment.xml"]).find("EXPERIMENT")
    if (
        enas.attrib["accession"] != accession
        or enae.attrib["accession"] != experiment.attrib["accession"]
    ):
        raise ValueError("ENA and NCBI identifiers differ")
    date = datetime.strptime(attrs["collection_date"], "%Y-%m-%d").date()
    genbank_dates = {r["collection_date"] for r in genbank_records.values()}
    genbank_vouchers = {r["specimen_voucher"] for r in genbank_records.values()}
    if len(genbank_dates) != 1 or len(genbank_vouchers) != 1:
        raise ValueError("GenBank source qualifiers disagree across chromosomes")
    genbank_literal = genbank_dates.pop()
    genbank_date = datetime.strptime(genbank_literal, "%d-%b-%Y").date()
    description = ET.fromstring(raw["bioproject.xml"]).findtext(".//ProjectDescr/Description")
    if "six linear chromosomes" not in description or "1,373 to 3,790 bp" not in description:
        raise ValueError("BioProject assembly description changed")
    return {
        "run": run.attrib["accession"],
        "experiment": experiment.attrib["accession"],
        "sra_sample": deposited_sample.attrib["accession"],
        "biosample": accession,
        "sample_alias": name,
        "bioproject": project,
        "study": experiment.find("STUDY_REF").attrib["accession"],
        "library_strategy": experiment.findtext(".//LIBRARY_STRATEGY"),
        "library_source": experiment.findtext(".//LIBRARY_SOURCE"),
        "paired": experiment.find(".//LIBRARY_LAYOUT/PAIRED") is not None,
        "instrument_model": experiment.findtext(".//INSTRUMENT_MODEL"),
        "reported_spots": int(run.attrib["total_spots"]),
        "reported_bases": int(run.attrib["total_bases"]),
        "tissue": attrs["tissue"],
        "development_stage": attrs["dev_stage"],
        "biosample_date_literal": attrs["collection_date"],
        "genbank_date_literal": genbank_literal,
        "date_difference_days": (date - genbank_date).days,
        "genbank_voucher_literal": genbank_vouchers.pop(),
        "collection_time_or_timezone_provided": False,
        "ena_identifier_confirmation": True,
        "genbank_voucher_alias_equivalence_established": False,
        "bioproject_description_chromosomes": 6,
        "bioproject_description_length_range_bp": [1373, 3790],
        "bioproject_description_completeness": "partial",
        "raw_reads_received_or_reassembled": False,
    }


def audit(directory):
    raw = load_inputs(directory)
    receiver = previous_receiver()
    current = records(raw["genbank-current-all.gb"], CURRENT, receiver)
    old = records(raw["morbakka-historical-versions.gb"], [f"{a}.1" for a in REVISED], receiver)
    archived_current = records(
        raw["morbakka-current-versions.gb"], [f"{a}.2" for a in REVISED], receiver
    )
    if any(current[v] != archived_current[v] for v in archived_current):
        raise ValueError("current records differ from retained exact version")
    if raw["genbank-current-all.gb"] != raw["morbakka-prior-current.gb"]:
        raise ValueError("eight-record snapshot has drifted")
    paper = ET.fromstring(raw["morbakka-article.xml"])
    table = next(t for t in paper.findall(".//table-wrap") if t.findtext("label") == "Table 1.")
    rows = {}
    for tr in table.findall(".//tr")[1:]:
        cells = ["".join(td.itertext()).strip() for td in tr]
        if len(cells) != 4 or cells[0] in rows:
            raise ValueError("invalid or duplicate article row")
        rows[cells[0]] = {"length_bp": int(cells[1]), "at_percent": float(cells[2])}
    if set(rows) != {f"Chr{i}" for i in range(1, 9)}:
        raise ValueError("article chromosome set differs")
    comparison = []
    for version, row in current.items():
        reported = rows["Chr" + row["chromosome"]]
        measured = 100 * row["at_bases"] / row["length_bp"]
        comparison.append(
            {
                "version": version,
                "chromosome": row["chromosome"],
                "paper_length_bp": reported["length_bp"],
                "deposited_length_bp": row["length_bp"],
                "paper_at_percent": reported["at_percent"],
                "deposited_at_percent": measured,
                "length_equal": reported["length_bp"] == row["length_bp"],
                "at_equal_to_paper_precision": round(measured, 1) == reported["at_percent"],
            }
        )
    chr8 = current["PV987729.2"]
    cds = [f for f in chr8["features"] if f["kind"] == "CDS"]
    if len(cds) != 1 or cds[0]["location"] != "1327..1989":
        raise ValueError("chromosome8 CDS contract differs")
    return {
        "schema_version": 1,
        "record_type": "derived_nonfunctional_source_provenance_audit",
        "reused_receiver_sha256": RECEIVER_SHA256,
        "inputs": {n: {"bytes": len(b), "sha256": digest(b)} for n, b in raw.items()},
        "fresh_eight_record_response_equals_prior_bytes": True,
        "table_comparison": comparison,
        "version_pairs": [pair_audit(old[f"{a}.1"], current[f"{a}.2"]) for a in REVISED],
        "genbank_feature_inventory": [
            {k: v for k, v in row.items() if k != "sequence"}
            for row in [*current.values(), *old.values()]
        ],
        "chr8_bounded_tests": terminal_and_window_audit(
            chr8["sequence"], 1327, 1989, rows["Chr8"]["length_bp"], rows["Chr8"]["at_percent"]
        ),
        "sample_chain": specimen_audit(raw, current),
        "scientific_admission": False,
        "new_biological_comparison_executed": False,
        "sequence_function_inferred": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.source_directory), indent=2, sort_keys=True))
