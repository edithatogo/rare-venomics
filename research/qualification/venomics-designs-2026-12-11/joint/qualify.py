"""Replay the published Bothrops clinical unit/timing audit; never fit associations.

Originals must match the received release. Public output contains only aggregate
checks; the optional joined clinical table must be outside the repository.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))

FIELDS = (
    "Gender",
    "Age (years)",
    "Municipality",
    "Anatomical site",
    "Time elapsed bite/assistance",
    "Previous history of snakebite",
    "Preadmission procedures",
    "Severity of envenomation*",
    "Unclottable blood§",
    "Edema*",
    "Local bleeding§",
    "Local ecchymosis§",
    "Pain§",
    "Systemic hemorrhage§",
    "Blistering§",
    "Complications after 48 hs",
)
BINARY = FIELDS[8:9] + FIELDS[10:15]
COMPLICATIONS = {"0", "compartment syndrome", "abscess", "cellulitis", "necrosis and abscess"}


def text(node: ET.Element) -> str:
    return " ".join("".join(node.itertext()).split())


def animal_key(value: str) -> str:
    # One exact source typo, supported by both metrics, clinical Table 1 and S2.
    if value.strip() == "BBATX_5":
        value = "BATX_5"
    match = re.fullmatch(r"BATX[_ ]?0*([1-9][0-9]*)", value.strip())
    if match is None:
        raise ValueError("unrecognised animal identifier")
    return "BATX" + match[1]


def delay_minutes(value: str) -> int:
    match = re.fullmatch(r"(?:(\d+)hs?)?(?:(\d+)min)?", value)
    if match is None or not any(match.groups()):
        raise ValueError("unsupported source delay")
    hours, minutes = (int(x or 0) for x in match.groups())
    if minutes >= 60 or hours * 60 + minutes <= 0:
        raise ValueError("invalid source delay")
    return hours * 60 + minutes


def clinical_table(root: ET.Element) -> tuple[list[str], dict[str, list[str]]]:
    table = root.find(".//table-wrap[@id='pntd.0008299.t001']")
    if table is None:
        raise ValueError("missing clinical table")
    headers = table.findall(".//thead/tr")
    if len(headers) != 1:
        raise ValueError("unexpected clinical header")
    keys = [animal_key(text(cell)) for cell in headers[0][1:]]
    if len(keys) != 14 or len(set(keys)) != 14:
        raise ValueError("clinical unit mismatch")
    data: dict[str, list[str]] = {}
    for row in table.findall(".//tbody/tr"):
        name, *values = [text(cell) for cell in row]
        if name in data or len(values) != len(keys) or any(not v for v in values):
            raise ValueError("duplicate, missing or misaligned clinical cells")
        data[name] = values
    if tuple(data) != FIELDS:
        raise ValueError("unreviewed clinical schema")
    for name in BINARY:
        if set(data[name]) - {"0", "1"}:
            raise ValueError("invalid binary clinical level")
    for name in ("Severity of envenomation*", "Edema*"):
        if set(data[name]) - {"1", "2", "3"}:
            raise ValueError("invalid ordinal level")
    if set(data[FIELDS[-1]]) - COMPLICATIONS:
        raise ValueError("unreviewed complication category")
    return keys, data


def self_check() -> None:
    for raw, expected in (("1h30min", 90), ("40min", 40), ("6hs30min", 390), ("2hs", 120)):
        assert delay_minutes(raw) == expected
    for raw in ("", "1h70min", "2.5h", "0min", "unknown", "1h30min extra"):
        try:
            delay_minutes(raw)
        except ValueError:
            continue
        raise AssertionError("unsupported time accepted")
    assert animal_key("BATX_05") == animal_key("BBATX_5") == "BATX5"
    for raw in ("Control", "BBATX_8", "BATX0", "BATX3/5"):
        try:
            animal_key(raw)
        except ValueError:
            continue
        raise AssertionError("unknown animal alias accepted")


def audit(source: Path, private_out: Path | None) -> dict[str, object]:
    from lysosomal_workbook_design import iter_rows, prepare

    manifest_path = ROOT / "research/releases/2026-12-11-v02-animal-originals/manifest.json"
    manifest = json.loads(manifest_path.read_text())
    bound = []
    for item in manifest["objects"]:
        if "/bothrops-pairs/" not in item["path_in_repo"]:
            continue
        path = source / Path(item["path_in_repo"]).name
        raw = path.read_bytes()
        if len(raw) != item["size_bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("source differs from received original")
        bound.append(
            {key: item[key] for key in ("source_url", "path_in_repo", "sha256", "size_bytes")}
        )
    if len(bound) != 4:
        raise ValueError("source manifest inventory changed")
    root = ET.parse(source / "PMC7302866.1.xml").getroot()
    keys, data = clinical_table(root)
    axes = []
    raw_aliases = Counter()
    with zipfile.ZipFile(source / "pntd.0008299.s001.xlsx") as book:
        sheets, strings = prepare(book)
        if list(sheets) != ["Planilha1"]:
            raise ValueError("unreviewed S1 worksheet")
        for number, cells in iter_rows(book, sheets["Planilha1"], strings):
            if number not in (4, 122):
                continue
            raw_ids = [v[1] for v in cells.values() if v[1] and v[1].startswith(("BATX", "BBATX"))]
            if len(raw_ids) != 28:
                raise ValueError("unreviewed S1 axes")
            raw_aliases.update(x for x in raw_ids if x.startswith("BBATX"))
            for side in (raw_ids[:14], raw_ids[14:]):
                axis = [animal_key(value) for value in side]
                if axis != keys:
                    raise ValueError("clinical and venom axes disagree")
                axes.append(axis)
    if len(axes) != 4:
        raise ValueError("missing S1 axis")
    delays = [delay_minutes(value) for value in data[FIELDS[4]]]
    ages = [int(value) for value in data[FIELDS[1]]]
    complication_presence = [int(value != "0") for value in data[FIELDS[-1]]]
    public: dict[str, object] = {
        "schema_version": 1,
        "record_type": "bothrops_joint_design_qualification",
        "analysis_date_brisbane": "2026-12-11",
        "source_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "source_hub_revision": "5d6bc611a16e39b061c670f60611a05a3b187afe",
        "inputs": bound,
        "commands": [
            "python research/qualification/venomics-designs-2026-12-11/joint/qualify.py --source <received-bothrops-directory> --out <receipt>"
        ],
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": sys.version.split()[0],
        "unit": "14 source-reported distinct animal-patient-exposure pairs; one case per source animal code",
        "clinical_rows": len(data),
        "clinical_columns": len(keys),
        "clinical_cells": len(data) * len(keys),
        "missing_clinical_cells": 0,
        "matching_venom_axes": len(axes),
        "explicit_alias_occurrences": dict(raw_aliases),
        "external_control_in_clinical_table": False,
        "biological_n": len(keys),
        "technical_duplicates_are_biological_replicates": False,
        "age_years_range": [min(ages), max(ages)],
        "bite_to_assistance_minutes_range": [min(delays), max(delays)],
        "binary_observation_counts": {name: dict(Counter(data[name])) for name in BINARY},
        "ordinal_observation_counts": {
            name: dict(Counter(data[name])) for name in (FIELDS[7], FIELDS[9])
        },
        "source_gender_counts": dict(Counter(data[FIELDS[0]])),
        "source_anatomical_site_counts": dict(Counter(data[FIELDS[3]])),
        "complication_source_category_counts": dict(Counter(data[FIELDS[-1]])),
        "derived_any_complication_counts": dict(Counter(complication_presence)),
        "any_complication_definition": "0 only when source literal is 0; otherwise present; retain original category; not necessarily the unpublished original analysis coding",
        "primary_candidate_endpoint": "source-reported unclottable blood at admission; not independently validated VICC",
        "primary_endpoint_group_sizes": [data[FIELDS[8]].count("1"), data[FIELDS[8]].count("0")],
        "fitted_associations": 0,
        "control_disposition": "unresolved pool-versus-single-animal description; excluded from all 14-pair comparisons",
        "n1_status": "prospective protocol; not frozen or admitted for inference",
    }
    if private_out is not None:
        destination = private_out.resolve()
        if destination.is_relative_to(ROOT):
            raise ValueError("patient-level output must remain outside repository")
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(
            [
                "source_animal_patient_event_key",
                *FIELDS,
                "bite_to_assistance_minutes",
                "any_complication_derived",
            ]
        )
        for i, key in enumerate(keys):
            writer.writerow(
                [key, *(data[name][i] for name in FIELDS), delays[i], complication_presence[i]]
            )
        raw = stream.getvalue().encode()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(raw)
        destination.chmod(0o600)
        public["private_projection"] = {
            "rows": len(keys),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
    return public


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--private-out", type=Path)
    args = parser.parse_args()
    self_check()
    result = audit(args.source, args.private_out)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "biological_n",
                    "clinical_cells",
                    "missing_clinical_cells",
                    "matching_venom_axes",
                    "fitted_associations",
                )
            }
        )
    )


if __name__ == "__main__":
    main()
