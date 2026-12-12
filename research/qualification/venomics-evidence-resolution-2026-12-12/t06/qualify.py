"""Bounded source-only joins and provenance checks for GSE240503.

Reads public originals kept outside Git. Does not execute author code, load raw
reads, calculate RNA response effects, infer person links, or export assay rows.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

RECEIVED = "research/qualification/venomics-source-followthrough-2026-12-12/t06/qualify.py"
RECEIVED_SHA256 = "ef675baf4fc4e7911b3cecb0a143484ffcfc2100f0cb56d12d0f5574ec64292b"
TIMES = ("0h", "8h", "24h", "D7", "2W", "6W", "12W")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def received(repo):
    path = repo / RECEIVED
    if digest(path) != RECEIVED_SHA256:
        raise ValueError("received source helper identity changed")
    spec = importlib.util.spec_from_file_location("received_t06_source", path)
    if spec is None or spec.loader is None:
        raise ValueError("received source helper unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def unique(rows, field):
    result = {}
    for row in rows:
        key = row[field]
        if not key or key in result:
            raise ValueError("missing or duplicate explicit source key")
        result[key] = row
    return result


def join_explicit(geo, archive):
    """Require three agreeing deposited keys; never use array position."""
    left = unique(geo, "experiment")
    right = unique(archive, "experiment_accession")
    unique(geo, "gsm")
    unique(geo, "biosample")
    unique(archive, "run_accession")
    unique(archive, "sample_accession")
    unique(archive, "library_name")
    if left.keys() != right.keys():
        raise ValueError("GEO and archive experiment sets differ")
    result = []
    for key in sorted(left):
        a, b = left[key], right[key]
        if a["gsm"] != b["library_name"] or a["biosample"] != b["sample_accession"]:
            raise ValueError("independent deposited identifiers disagree")
        count, bases = int(b["read_count"]), int(b["base_count"])
        if count <= 0 or bases <= 0:
            raise ValueError("archive read or base count is not positive")
        if bases % count:
            raise ValueError("observed archive mean bases per read is no longer integral")
        result.append({**a, "reads": count, "bases_per_read": bases // count})
    return result


def geo_records(path, helper, soft):
    native = soft(path, "SAMPLE")
    checked = helper.metadata_records(path, soft)
    by_name = unique(checked, "name")
    result = []
    for record in native:
        names = [v for v in record["Sample_description"] if v != "column name description"]
        experiments = [
            v.rsplit("=", 1)[1] for v in record["Sample_relation"] if v.startswith("SRA:")
        ]
        biosamples = [
            v.rsplit("/", 1)[1] for v in record["Sample_relation"] if v.startswith("BioSample:")
        ]
        if len(names) != 1 or len(experiments) != 1 or len(biosamples) != 1:
            raise ValueError("source does not supply one explicit relation")
        result.append(
            {
                **by_name[names[0]],
                "gsm": record["accession"][0],
                "experiment": experiments[0],
                "biosample": biosamples[0],
            }
        )
    return result, sum(
        any("75" in v and "bp" in v for v in r["Sample_extract_protocol_ch1"]) for r in native
    )


def archive_aggregates(rows, archive, anonymous_reads):
    cells = Counter((r["group"], r["time"], r["bases_per_read"]) for r in rows)
    batches = defaultdict(Counter)
    for row in rows:
        batches[row["batch"]][row["bases_per_read"]] += 1
    patterns = Counter(tuple(sorted(v.items())) for v in batches.values())
    observed = [Decimal(r["reads"]) for r in rows]
    overlap = sum((Counter(observed) & Counter(anonymous_reads)).values())
    return {
        "assays": len(rows),
        "one_run_per_experiment": True,
        "explicit_key_agreements": {
            "GEO_SRA_experiment": len(rows),
            "BioSample": len(rows),
            "GSM_library_name": len(rows),
        },
        "run_properties": {
            field: dict(sorted(Counter(r[field] for r in archive).items()))
            for field in (
                "library_layout",
                "library_strategy",
                "instrument_platform",
                "instrument_model",
                "study_accession",
                "secondary_study_accession",
            )
        },
        "read_count_range": [min(r["reads"] for r in rows), max(r["reads"] for r in rows)],
        "raw_FASTQ_metadata": {
            "files": sum(len(r["fastq_bytes"].split(";")) for r in archive),
            "total_compressed_bytes": sum(
                int(v) for r in archive for v in r["fastq_bytes"].split(";")
            ),
            "provider_MD5_entries": sum(len(r["fastq_md5"].split(";")) for r in archive),
            "raw_files_acquired": 0,
        },
        "read_count_ranges_by_group": [
            {
                "group": group,
                "assays": len(selected),
                "minimum": min(r["reads"] for r in selected),
                "maximum": max(r["reads"] for r in selected),
            }
            for group in ("VAP", "HC", "PAP")
            if (selected := [r for r in rows if r["group"] == group])
        ],
        "mean_bases_per_read_counts": dict(
            sorted(Counter(r["bases_per_read"] for r in rows).items())
        ),
        "mean_bases_per_read_by_group_time": [
            {"group": g, "time": t, "mean_bases_per_read": b, "assays": n}
            for (g, t, b), n in sorted(cells.items())
        ],
        "author_prefix_families": len(batches),
        "prefix_families_with_one_mean_read_length": sum(len(v) == 1 for v in batches.values()),
        "prefix_read_length_patterns": [
            {
                "mean_bases_per_read_and_assays": [list(pair) for pair in pattern],
                "prefix_families": n,
            }
            for pattern, n in sorted(patterns.items())
        ],
        "published_anonymous_read_count_comparison": {
            "source_cells": len(anonymous_reads),
            "archive_runs": len(rows),
            "exact_multiset_equal": sorted(observed) == sorted(anonymous_reads),
            "exact_multiset_intersection": overlap,
            "source_only_entries": len(anonymous_reads) - overlap,
            "archive_only_entries": len(rows) - overlap,
            "source_minus_archive_total_reads": str(sum(anonymous_reads) - sum(observed)),
            "row_order_or_person_correspondence_inferred": False,
        },
        "limits": [
            "Read depth is assay linked; quality scores, alignment rates, contamination and eligibility are not established.",
            "Bases divided by reads is an archive-metadata mean, not a FASTQ inspection or an explanation of the 75/85 discrepancy.",
            "Constant read-length strata within prefixes do not identify extraction, library-preparation or physical sequencing batches.",
        ],
    }


def history_audit(source):
    with zipfile.ZipFile(source / "systact-code.zip") as archive:
        if archive.testzip() is not None:
            raise ValueError("author archive CRC failed")
        files = {}
        for info in archive.infolist():
            if not info.is_dir():
                data = archive.read(info)
                path = info.filename.split("/", 1)[1]
                files[path] = {
                    "path": path,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "git_blob_sha1": hashlib.sha1(
                        b"blob " + str(len(data)).encode() + b"\0" + data, usedforsecurity=False
                    ).hexdigest(),
                }
    commits = json.loads((source / "gitlab-commits.json").read_text())
    results = []
    for index, commit in enumerate(commits):
        expected_parents = [commits[index + 1]["id"]] if index + 1 < len(commits) else []
        if commit["parent_ids"] != expected_parents:
            raise ValueError("public main history is not the observed complete linear chain")
        tree = json.loads((source / ("gitlab-tree-" + commit["id"] + ".json")).read_text())
        blobs = {item["path"]: item["id"] for item in tree if item["type"] == "blob"}
        matches = [
            path for path, identity in files.items() if blobs.get(path) == identity["git_blob_sha1"]
        ]
        results.append(
            {
                "commit": commit["id"],
                "parents": commit["parent_ids"],
                "committed_date": commit["committed_date"],
                "tree_entries": len(tree),
                "blobs": len(blobs),
                "zenodo_files_identical": len(matches),
                "changed_shared_paths": sorted(
                    p for p in files.keys() & blobs.keys() if p not in matches
                ),
                "paths_additional_to_zenodo": sorted(blobs.keys() - files.keys()),
            }
        )
    if len(files) != 38 or results[0]["zenodo_files_identical"] != 38:
        raise ValueError("received archive no longer equals the public head tree")
    return {
        "observed_main_commits": len(commits),
        "observed_public_branches": len(json.loads((source / "gitlab-branches.json").read_text())),
        "observed_tags": len(json.loads((source / "gitlab-tags.json").read_text())),
        "observed_releases": len(json.loads((source / "gitlab-releases.json").read_text())),
        "zenodo_versions_returned": len(
            json.loads((source / "zenodo-code-versions.json").read_text())["hits"]["hits"]
        ),
        "files": [files[p] for p in sorted(files)],
        "history": results,
        "author_scripts_executed": False,
        "scope": "The public branch and returned complete API pages only; no claim about private or deleted history.",
    }


def day7_design(rows, rank):
    people = sorted({r["person"] for r in rows if r["group"] == "VAP" and r["time"] == "D7"})
    selected = [r for r in rows if r["person"] in people and r["time"] in ("0h", "D7")]
    if any(sum(r["person"] == person for r in selected) != 2 for person in people):
        raise ValueError("complete-pair Day7 family changed")
    batches = sorted({r["batch"] for r in selected})
    nuisance = [
        [int(r["person"] == p) for p in people] + [int(r["batch"] == b) for b in batches[1:]]
        for r in selected
    ]
    full = [n + [int(r["time"] == "D7")] for n, r in zip(nuisance, selected, strict=True)]
    contrast = [0] * (len(full[0]) - 1) + [1]
    return {
        "group": "VAP",
        "rows": len(selected),
        "complete_pairs": len(people),
        "author_prefixes": len(batches),
        "columns": len(full[0]),
        "rank": rank(full),
        "nuisance_rank": rank(nuisance),
        "residual_df": len(selected) - rank(full),
        "Day7_minus_baseline_estimable": rank(full + [contrast]) == rank(full),
        "scope": "Prospective subset design only. Exact rational rank using received helper; no outcome matrix or fit.",
    }


def tableau_audit(path):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        twb = [i for i in infos if i.filename.endswith(".twb")]
        if len(twb) != 1 or twb[0].file_size > 2000000:
            raise ValueError("unexpected public workbook structure")
        data = archive.read(twb[0])
        root = ET.fromstring(data)
        sources = root.findall("./datasources/datasource")
        xml = " ".join(ET.tostring(s, encoding="unicode") for s in sources)
        return {
            "zip_members": len(infos),
            "hyper_extracts": sum(i.filename.endswith(".hyper") for i in infos),
            "workbook_xml_bytes": len(data),
            "workbook_xml_sha256": hashlib.sha256(data).hexdigest(),
            "data_sources_including_parameters": len(sources),
            "worksheets": len(root.findall("./worksheets/worksheet")),
            "datasource_metadata_RNA_RIN_GSM_SRX_tokens": {
                term: len(re.findall(r"\b" + term + r"\b", xml))
                for term in ("RNA", "RIN", "GSM", "SRX")
            },
            "percent_living_field": "% Of Living" in xml,
            "gating_strategy_field": "Gating Strategy" in xml,
            "extract_rows_read": False,
            "role": "Public processed CyTOF workbook metadata; no RNA measurement or QC join recovered.",
        }


def audit(repo, source):
    register = Path(__file__).with_name("sources.json")
    objects = json.loads(register.read_text())["objects"]
    for item in objects:
        path = source / item["name"]
        if path.stat().st_size != item["bytes"] or digest(path) != item["sha256"]:
            raise ValueError("pinned source size or SHA256 differs")
    helper = received(repo)
    iter_rows, prepare, rank, soft = helper.load_helpers(repo)
    geo, nominal_75 = geo_records(source / "GSE240503-gsm.txt", helper, soft)
    with (source / "ena-study-read-runs.tsv").open() as stream:
        archive = list(csv.DictReader(stream, delimiter="\t"))
    rows = join_explicit(geo, archive)
    with zipfile.ZipFile(source / "41467_2024_54684_MOESM4_ESM.xlsx") as book:
        targets, strings = prepare(book)
        anonymous_reads = helper.numeric(
            [
                r[9]
                for n, r in iter_rows(book, targets["Supplementary Fig. 6"], strings)
                if n >= 2 and 9 in r
            ]
        )
    technical = archive_aggregates(rows, archive, anonymous_reads)
    technical["GEO_records_with_nominal_75bp_protocol"] = nominal_75
    availability = []
    schedules = {
        "VAP": (18, ("0h", "8h", "24h", "D7")),
        "PAP": (16, ("0h", "24h", "2W", "6W", "12W")),
        "HC": (10, TIMES),
    }
    for group, (enrolled, visits) in schedules.items():
        selected = [r for r in rows if r["group"] == group]
        people = len({r["person"] for r in selected})
        availability.append(
            {
                "group": group,
                "reported_enrolled_people": enrolled,
                "source_labelled_people": people,
                "scheduled_visits": list(visits),
                "deposited_assays": len(selected),
                "nominal_enrolled_person_visit_slots": enrolled * len(visits),
                "slots_without_deposited_assays": enrolled * len(visits) - len(selected),
                "absent_slots_within_deposited_people": people * len(visits) - len(selected),
                "deposited_assays_by_time": {
                    v: sum(r["time"] == v for r in selected) for v in visits
                },
            }
        )
    return {
        "schema_version": 1,
        "date": "2026-12-12",
        "timezone": "Australia/Brisbane",
        "source": "GSE240503",
        "status": "source_qualification_only",
        "new_biological_effects_computed": False,
        "scientific_admission": False,
        "participant_or_assay_rows_exported": False,
        "source_register_sha256": digest(register),
        "qualifier_sha256": digest(Path(__file__)),
        "received_helper": {"path": RECEIVED, "sha256": RECEIVED_SHA256},
        "source_objects_verified": len(objects),
        "archive_QC": technical,
        "availability": availability,
        "prospective_complete_pair_Day7_design": day7_design(rows, rank),
        "availability_limit": "Nominal schedule arithmetic, not an inferred collection, exclusion or missingness-reason ledger.",
        "code_history": history_audit(source),
        "public_i3Dare": tableau_audit(source / "tableau-public-workbook.twb"),
    }


def self_test():
    geo = [{"gsm": "GSM_TEST", "experiment": "SRX_TEST", "biosample": "SAMN_TEST"}]
    record = {
        "experiment_accession": "SRX_TEST",
        "sample_accession": "SAMN_TEST",
        "library_name": "GSM_TEST",
        "run_accession": "SRR_TEST",
        "read_count": "10",
        "base_count": "750",
    }
    if join_explicit(geo, [record])[0]["bases_per_read"] != 75:
        raise AssertionError("positive explicit-join control failed")
    bad = [
        ([record, record], "duplicate experiment"),
        ([dict(record, experiment_accession="SRX_OTHER")], "experiment set mismatch"),
        ([dict(record, sample_accession="SAMN_OTHER")], "BioSample mismatch"),
        ([dict(record, library_name="GSM_OTHER")], "GSM mismatch"),
        ([dict(record, read_count="0")], "zero depth"),
        ([dict(record, base_count="751")], "nonintegral observed archive stratum"),
    ]
    for archive, label in bad:
        try:
            join_explicit(geo, archive)
        except ValueError:
            continue
        raise AssertionError(label + " was accepted")
    return {
        "status": "passed",
        "positive_explicit_join_controls": 1,
        "rejected_controls": [label for _, label in bad],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), sort_keys=True))
        return
    if args.repo_root is None or args.source_root is None or args.output is None:
        parser.error("repo-root, source-root and output are required")
    result = audit(args.repo_root, args.source_root)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(
        json.dumps(
            {
                "status": result["status"],
                "verified_sources": result["source_objects_verified"],
                "assays": result["archive_QC"]["assays"],
            }
        )
    )


if __name__ == "__main__":
    main()
