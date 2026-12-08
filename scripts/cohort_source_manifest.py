"""Build private, source-bound Kabuki candidate covariates; never admit an analysis.

Reuse the received molecular decisions and bounded workbook reader. A source
label, array key, person and specimen remain distinct. Only aggregate receipts
may enter Git; individual source rows stay in ignored local data directories.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import tempfile
import zipfile
from pathlib import Path
from typing import cast

import molecular_replay
import replication_source_replay
from lysosomal_workbook_design import Cell, iter_rows, prepare

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK_SHA256 = "cf50f0b1c733aeed612dfc5756bdf6e2d712ebcb5cf4635746ddd398180204a1"
POLICY = "kabuki-source-cohort-sex-chip-v2"
COLLECTION_AGE_UNIT_BASIS = "years_inferred_from_study_context_not_explicit_workbook_unit"
Record = dict[str, object]
HOLDS = ["raw_assay_duplicate_review", "cohort_qc", "post_qc_design", "method_acceptance", "n1"]
SOURCE_RECRUITMENT: Record = {
    "status": "source_reported_distinct_recruitment_no_known_overlap",
    "review_date": "2026-12-08",
    "scope": "selected GSE97362 and GSE116300 source cohorts only",
    "genetic_relatedness": "unknown",
    "person_level_overlap_directly_verified": False,
    "sources": {
        "GSE97362": {
            "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/",
            "locators": [
                "Material and Methods / Research Participants / Discovery Cohort (JATS sec2.1.1)",
                "Material and Methods / Research Participants / Control DNA Samples (JATS sec2.1.4)",
            ],
            "case_recruitment": "SickKids and Center for Human Genetics",
            "control_recruitment": "Simons Simplex Collection, SickKids and Michigan",
        },
        "GSE116300": {
            "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/",
            "locators": ["Materials and methods / Patient samples"],
            "case_recruitment": "Escola Paulista de Medicina and Universidade de Sao Paulo",
            "control_recruitment": "unaffected age/sex/ethnicity-matched controls from the same Brazilian centres",
        },
    },
    "limits": [
        "Study-reported separate recruitment does not prove genetic unrelatedness.",
        "Participant, specimen and family identifiers are not inferred from assay labels.",
        "Raw-assay duplicate review is part of prospective QC; no independent person count is asserted.",
    ],
}


def number(value: str) -> float:
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError("invalid source age")
    return result


def literal(cell: Cell | None) -> str:
    if cell is None or cell[2] is not None or cell[0] not in {"text", "n"} or cell[1] is None:
        raise ValueError("missing, formula or unsupported source cell")
    return " ".join(cell[1].split())


def collection_ages(workbook: bytes) -> dict[str, float]:
    if hashlib.sha256(workbook).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("published workbook identity differs")
    with zipfile.ZipFile(io.BytesIO(workbook)) as book:
        sheets, strings = prepare(book)
        rows = dict(iter_rows(book, sheets["TS4.KMT2Dphenotype"], strings))
        if literal(rows[4].get(3)) != "Age at Blood Collection":
            raise ValueError("collection-age source semantics differ")
        result: dict[str, float] = {}
        for index in range(5, 16):
            label = literal(rows[index].get(1))
            if not label or label in result:
                raise ValueError("ambiguous collection-age label")
            result[label] = number(literal(rows[index].get(3)))
        return result


def records(raw: bytes) -> dict[str, str]:
    result: dict[str, str] = {}
    for record in re.split(r"(?=^\^SAMPLE = )", "\n".join(raw.decode().splitlines()), flags=re.M)[
        1:
    ]:
        assay = record.splitlines()[0].removeprefix("^SAMPLE = ").strip()
        if re.fullmatch(r"GSM[0-9]+", assay) is None or assay in result:
            raise ValueError("invalid or duplicate assay")
        result[assay] = record
    return result


def field(record: str, name: str, *, characteristic: bool = False) -> str:
    prefix = (
        "!Sample_characteristics_ch1 = " + name + ":"
        if characteristic
        else "!Sample_" + name + " ="
    )
    values = re.findall(r"^" + re.escape(prefix) + r" *(.+)$", record, flags=re.M | re.I)
    if len(values) != 1 or not values[0].strip():
        raise ValueError("missing or ambiguous source field")
    return " ".join(values[0].split())


def project(
    sources: dict[str, bytes],
    declarations: list[Record],
    diagnosis_ages: dict[str, float],
    published_ages: dict[str, float],
) -> tuple[Record, Record]:
    """Project already received decisions; preserve every input assay disposition."""
    selected = {str(row["assay_accession"]): row for row in declarations}
    if len(selected) != len(declarations):
        raise ValueError("duplicate selected assay")
    observed: set[str] = set()
    matched: set[str] = set()
    array_keys: set[str] = set()
    source_labels: set[tuple[str, str]] = set()
    age_labels: set[str] = set()
    rows: list[Record] = []
    age_disagreements = 0
    counts: dict[str, Record] = {}
    for series, raw in sorted(sources.items()):
        source = records(raw)
        if observed.intersection(source):
            raise ValueError("assay occurs in multiple source series")
        observed.update(source)
        cases = controls = 0
        for assay, record in sorted(source.items()):
            row: Record = {"dataset_accession": series, "assay_accession": assay}
            rows.append(row)
            if assay not in selected:
                row.update(status="not_selected_for_this_comparison", analysis_admitted=False)
                continue
            declared = selected[assay]
            if declared["dataset_accession"] != series:
                raise ValueError("selected source series differs")
            matched.add(assay)
            discovery = series == "GSE97362"
            label = field(record, "description" if discovery else "title")
            if (series, label) in source_labels:
                raise ValueError("ambiguous selected source label")
            source_labels.add((series, label))
            pairs = re.findall(r"^!Sample_supplementary_file = (.+)$", record, re.M)
            channel_keys = [
                re.search(r"([0-9]+_R[0-9]{2}C[0-9]{2})_(Red|Grn)\.idat\.gz$", url) for url in pairs
            ]
            if len(channel_keys) != 2 or any(key is None for key in channel_keys):
                raise ValueError("missing or unsupported IDAT pair")
            keys = [cast(re.Match[str], key) for key in channel_keys]
            array_key = keys[0][1]
            if keys[1][1] != array_key or {key[2] for key in keys} != {"Red", "Grn"}:
                raise ValueError("IDAT channel keys differ")
            if array_key in array_keys:
                raise ValueError("duplicate selected array key")
            array_keys.add(array_key)
            chip, position = array_key.split("_")
            if not discovery and (
                field(record, "slide id", characteristic=True) != chip
                or field(record, "array position", characteristic=True) != position
            ):
                raise ValueError("source and IDAT array key differ")
            case = declared["role"] == "case"
            cases += int(case)
            controls += int(not case)
            source_age = (
                number(field(record, "age (years)", characteristic=True)) if discovery else None
            )
            collection_age = None
            if discovery and case:
                if label not in published_ages:
                    raise ValueError("no exact published collection-age join")
                age_labels.add(label)
                collection_age = published_ages[label]
                age_disagreements += int(collection_age != source_age)
            diagnosis_age = diagnosis_ages.get(assay)
            if (not discovery and case) != (diagnosis_age is not None):
                raise ValueError("diagnosis-age source membership differs")
            row.update(
                source_label=label,
                participant_id=None,
                specimen_id=None,
                family_id=None,
                independence="unknown",
                source_subject_evidence="published_study_label_not_verified_person_identity",
                array_key=array_key,
                idat_urls=sorted(pairs),
                role=declared["role"],
                partition=declared["partition"],
                molecular_eligibility=declared["molecular_eligibility"],
                sex=replication_source_replay.sex(
                    field(record, "gender" if discovery else "sex", characteristic=True)
                ),
                chip=chip,
                array_position=position,
                source_age_years=source_age,
                source_age_semantics="recorded_years_timing_unspecified"
                if discovery
                else "not_supplied",
                published_collection_age_years=collection_age,
                published_collection_age_unit_basis=COLLECTION_AGE_UNIT_BASIS
                if collection_age is not None
                else None,
                diagnosis_age_years=diagnosis_age,
                primary_covariates=["sex", "chip"],
                primary_age_years=None,
                status="held_candidate",
                holds=list(HOLDS),
                analysis_admitted=False,
            )
        counts[series] = {
            "source_assays": len(source),
            "selected_cases": cases,
            "selected_native_controls": controls,
        }
    if (
        matched != selected.keys()
        or age_labels != published_ages.keys()
        or set(diagnosis_ages) - matched
    ):
        raise ValueError("source/decision/age coverage differs")
    report: Record = {
        "policy": POLICY,
        "source_recruitment_assessment": SOURCE_RECRUITMENT,
        "source_counts": counts,
        "selected_assays": len(selected),
        "held_candidates": len(selected),
        "not_selected_for_this_comparison": len(rows) - len(selected),
        "published_case_collection_age_joins": len(age_labels),
        "published_collection_age_unit_basis": COLLECTION_AGE_UNIT_BASIS,
        "published_case_collection_age_disagreements_with_geo": age_disagreements,
        "native_control_collection_ages_verified": 0,
        "replication_diagnosis_ages_not_used_as_collection_age": len(diagnosis_ages),
        "duplicate_selected_array_keys": 0,
        "primary_covariates": ["sex", "chip"],
        "analysis_admitted": False,
        "independent_participant_count": None,
        "outcome_data_used": False,
    }
    return {
        "schema_version": 1,
        "policy": POLICY,
        "source_recruitment_assessment": SOURCE_RECRUITMENT,
        "analysis_admitted": False,
        "samples": rows,
    }, report


class Arguments(argparse.Namespace):
    discovery_geo: Path
    discovery_supplement: Path
    discovery_workbook: Path
    replication_geo: Path
    replication_curated: Path
    out: Path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "discovery-geo",
        "discovery-supplement",
        "discovery-workbook",
        "replication-geo",
        "replication-curated",
        "out",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv, namespace=Arguments())
    out = args.out.absolute()
    if out.resolve() != out or not out.is_relative_to(ROOT / "data" / "silver"):
        raise ValueError("private output must be a new directory under ignored data/silver")
    inputs = {
        name: cast(Path, getattr(args, name)).read_bytes()
        for name in (
            "discovery_geo",
            "discovery_supplement",
            "discovery_workbook",
            "replication_geo",
            "replication_curated",
        )
    }
    with tempfile.TemporaryDirectory() as temporary:
        receiving = Path(temporary) / "discovery"
        for name in ("discovery_geo", "discovery_supplement"):
            (Path(temporary) / name).write_bytes(inputs[name])
        with contextlib.redirect_stdout(io.StringIO()):
            molecular_replay.main(
                [
                    "--geo",
                    str(Path(temporary) / "discovery_geo"),
                    "--supplement",
                    str(Path(temporary) / "discovery_supplement"),
                    "--out",
                    str(receiving),
                ]
            )
        first = cast(Record, json.loads((receiving / "declared-samples.json").read_bytes()))
        discovery = cast(list[Record], first["samples"])
    replication_report, second, decisions = replication_source_replay.review(
        inputs["replication_geo"], inputs["replication_curated"]
    )
    replication = cast(list[Record], second["samples"])
    diagnoses = {
        str(row["assay_accession"]): cast(float, row["curated_diagnosis_age_years"])
        for row in decisions
    }
    manifest, report = project(
        {
            "GSE97362": inputs["discovery_geo"],
            "GSE116300": inputs["replication_geo"],
        },
        discovery + replication,
        diagnoses,
        collection_ages(inputs["discovery_workbook"]),
    )
    report["replication_source_replay"] = replication_report
    report["source_sha256"] = {
        name: hashlib.sha256(raw).hexdigest() for name, raw in inputs.items()
    }
    report["code_sha256"] = {
        name: hashlib.sha256((ROOT / "scripts" / name).read_bytes()).hexdigest()
        for name in (
            "cohort_source_manifest.py",
            "molecular_replay.py",
            "replication_source_replay.py",
            "lysosomal_workbook_design.py",
            "lysosomal_workbook_structure.py",
        )
    }
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name, value in (
        ("candidate-cohort.local.json", manifest),
        (
            "selected-declarations.local.json",
            {"schema_version": 1, "samples": discovery + replication},
        ),
    ):
        payload = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        path = out / name
        path.write_bytes(payload)
        path.chmod(0o600)
        report[name + "_sha256"] = hashlib.sha256(payload).hexdigest()
    (out / "aggregate.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
