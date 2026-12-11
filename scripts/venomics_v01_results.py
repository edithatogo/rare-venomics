"""Finite-cohort V01 ascertainment and separately labelled published aggregates.

The consumer reuses the pinned source qualification, reads no original scripts,
and returns no patient/sample keys, clinical dates or individual derived flags.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "research/analyses/venomics-first-results-2026-12-11/v01"
QUALIFIER = "research/qualification/venomics-designs-2026-12-11/v01/qualify.py"
QUALIFIER_SHA256 = "0499c2887f090dee98ac91c241188840e8f7918d8eba872d25eaab043b2abaeb"
PROTOCOL_SHA256 = "f6069678daec2396e5d8259962fb798bf928c55118edd93c0770bb9673361b5e"
CODE = "Standardized Test Code (custom abbreviation)"
CENSOR = "Censoring Type (left/right/none)"
MARKERS = ("FIB", "INR", "DD")
STATES = ("negative", "positive", "indeterminate", "unmeasured")
CATEGORIES = ("0", "1", "2", "3", "unassessable")
THRESHOLDS = {"FIB": Decimal("1.5"), "INR": Decimal("1.2"), "DD": Decimal("1.0")}
UNITS = {"FIB": {"g/L"}, "INR": {""}, "DD": {"ug/mL"}}
WINDOWS = {
    "first_24h": (0, 24),
    "24_48h": (24, 48),
    "48_72h": (48, 72),
    "72_168h": (72, 168),
    "inpatient": (0, float("inf")),
}
Row = dict[str, str]
Result = dict[str, Any]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def measurement_state(row: Row) -> str:
    """Classify a strict threshold only when the entire closed interval allows it."""
    code, censor = row[CODE], row[CENSOR]
    if code not in MARKERS or row["Unit"] not in UNITS[code]:
        raise ValueError("unexpected marker or unit")
    if censor not in ("", "none", "left", "right"):
        raise ValueError("unexpected censoring label")
    if row["Value"] == "-----":
        if censor in ("left", "right"):
            raise ValueError("censored result has no numeric boundary")
        return "unmeasured"
    value = Decimal(row["Value"])
    if not value.is_finite():
        raise ValueError("non-finite laboratory value")
    if censor in ("left", "right") and Decimal(row["Reporting Limit / Threshold"]) != value:
        raise ValueError("censoring boundary differs from value")
    threshold = THRESHOLDS[code]
    if censor not in ("left", "right"):
        positive = value < threshold if code == "FIB" else value > threshold
        return "positive" if positive else "negative"
    if code == "FIB":
        if censor == "left" and value < threshold:
            return "positive"
        if censor == "right" and value >= threshold:
            return "negative"
    else:
        if censor == "right" and value > threshold:
            return "positive"
        if censor == "left" and value <= threshold:
            return "negative"
    return "indeterminate"


def window_state(observations: list[str]) -> str:
    if "positive" in observations:
        return "positive"
    if "indeterminate" in observations or (
        "unmeasured" in observations and "negative" in observations
    ):
        return "indeterminate"
    return "negative" if "negative" in observations else "unmeasured"


def category(states: dict[str, str]) -> str:
    if any(value not in ("negative", "positive") for value in states.values()):
        return "unassessable"
    return str(sum(value == "positive" for value in states.values()))


def transition(pairs: list[tuple[str, str]], family: tuple[str, ...]) -> Result:
    counts = Counter(pairs)
    return {
        "row_first_24h": list(family),
        "column_inpatient": list(family),
        "counts": [[counts[(left, right)] for right in family] for left in family],
        "denominator": len(pairs),
    }


def ascertainment(patients: list[Row], labs: list[Row]) -> Result:
    """Compute only finite patient counts, never record-weighted prevalence."""
    people = {row["Patient ID"]: row for row in patients}
    if len(people) != len(patients) or not people or "" in people:
        raise ValueError("missing or duplicate patient keys")
    seen: set[tuple[str, str]] = set()
    data: dict[str, dict[str, dict[str, list[str]]]] = {
        window: {pid: {marker: [] for marker in MARKERS} for pid in people} for window in WINDOWS
    }
    stay: dict[str, float] = {}
    for pid, person in people.items():
        stay[pid] = (
            datetime.fromisoformat(person["Discharge Timestamp"])
            - datetime.fromisoformat(person["Admission Timestamp"])
        ).total_seconds() / 3600
        if stay[pid] < 0:
            raise ValueError("negative admission duration")
    excluded = Counter[str]()
    for row in labs:
        key = (row["Sample ID"], row[CODE])
        if key in seen or not all(key):
            raise ValueError("missing or duplicate sample/analyte key")
        seen.add(key)
        pid = row["Patient ID"]
        if pid not in people:
            raise ValueError("laboratory patient key has no admission")
        if row[CODE] not in MARKERS:
            continue
        person = people[pid]
        hour = (
            datetime.fromisoformat(row["Collection Timestamp"])
            - datetime.fromisoformat(person["Admission Timestamp"])
        ).total_seconds() / 3600
        if hour < 0 or hour > stay[pid]:
            excluded["before_admission" if hour < 0 else "after_discharge"] += 1
            continue
        state = measurement_state(row)
        for window, (lower, upper) in WINDOWS.items():
            if lower <= hour < upper:
                data[window][pid][row[CODE]].append(state)
    states = {
        window: {
            pid: {marker: window_state(values) for marker, values in rows.items()}
            for pid, rows in persons.items()
        }
        for window, persons in data.items()
    }
    availability: Result = {}
    summaries: Result = {}
    for window in WINDOWS:
        availability[window] = {
            "cohort_denominator": len(people),
            "still_inpatient_at_window_start": sum(v >= WINDOWS[window][0] for v in stay.values()),
            "numeric_measurement_present": {
                marker: sum(
                    any(v != "unmeasured" for v in person[marker])
                    for person in data[window].values()
                )
                for marker in MARKERS
            },
            "all_three_numeric_present": sum(
                all(any(v != "unmeasured" for v in rows[marker]) for marker in MARKERS)
                for rows in data[window].values()
            ),
        }
        if window not in ("first_24h", "inpatient"):
            continue
        cats = Counter(category(value) for value in states[window].values())
        summaries[window] = {
            "marker_states": {
                marker: {
                    state: sum(p[marker] == state for p in states[window].values())
                    for state in STATES
                }
                for marker in MARKERS
            },
            "categories": {name: cats[name] for name in CATEGORIES},
            "evaluable_denominator": len(people) - cats["unassessable"],
            "unassessable_reasons_overlap": {
                state: sum(state in p.values() for p in states[window].values())
                for state in ("unmeasured", "indeterminate")
            },
        }
    pairs = [
        (category(states["first_24h"][pid]), category(states["inpatient"][pid])) for pid in people
    ]
    evaluable = [(a, b) for a, b in pairs if "unassessable" not in (a, b)]
    marker_transitions: Result = {}
    for marker in MARKERS:
        marker_pairs = [
            (states["first_24h"][pid][marker], states["inpatient"][pid][marker]) for pid in people
        ]
        if ("positive", "negative") in marker_pairs:
            raise ValueError("nested cumulative marker state lost positivity")
        marker_transitions[marker] = {
            **transition(marker_pairs, STATES),
            "paired_evaluable_denominator": sum(
                a in STATES[:2] and b in STATES[:2] for a, b in marker_pairs
            ),
            "negative_to_positive": marker_pairs.count(("negative", "positive")),
        }
    return {
        "patient_denominator": len(people),
        "availability": availability,
        "window_summaries": summaries,
        "composite_transition_all_patients": transition(pairs, CATEGORIES),
        "composite_transition_paired_evaluable": transition(evaluable, CATEGORIES[:4]),
        "paired_evaluable_flag_count_change": {
            "increased": sum(int(b) > int(a) for a, b in evaluable),
            "same": sum(a == b for a, b in evaluable),
            "decreased": sum(int(b) < int(a) for a, b in evaluable),
            "denominator": len(evaluable),
        },
        "marker_transitions": marker_transitions,
        "excluded_selected_marker_records": dict(sorted(excluded.items())),
        "interpretation": "Cumulative recorded ascertainment, not recovery, treatment effect or confirmed VICC",
    }


def australian_tables(raw: bytes) -> Result:
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    cells = {(row["sheet"], row["cell"]): row["value"] for row in rows}
    if len(cells) != len(rows):
        raise ValueError("duplicate published source cell")

    def read(sheet: str, row: int, columns: str) -> dict[str, str]:
        return {column: cells.get((sheet, f"{column}{row}"), "") for column in columns}

    table6 = [
        {
            "source_row": row,
            "stratum": stratum,
            "label": label,
            "cases_C_D_E_male_female_persons": read("Table6", row, "CDE"),
            "crude_rates_K_L_M_male_female_persons": read("Table6", row, "KLM"),
        }
        for row, stratum, label in [(r, "age", cells[("Table6", f"B{r}")]) for r in range(6, 12)]
        + [(r, "remoteness", cells[("Table6", f"B{r}")]) for r in range(14, 19)]
        + [(20, "all", "Total")]
    ]
    categories = {
        3: "Venomous snakes and lizards",
        14: "Spiders",
        21: "Hornets, wasps and bees",
        27: "Bee allergy",
        29: "Scorpions",
        31: "Centipedes and venomous millipedes",
        33: "Other venomous arthropods",
        39: "Jellyfish",
        46: "Stinging fish",
        48: "Venomous octopus",
        50: "Stingray",
        52: "Other specified venomous animals",
    }
    table7 = [
        {"source_row": row, "label": label, "published_C_to_H": read("Table7", row, "CDEFGH")}
        for row, label in categories.items()
    ]
    total = int(cells[("Table6", "E20")])
    if sum(int(cells[("Table7", f"C{row}")]) for row in categories) != total:
        raise ValueError("exclusive animal partition does not reproduce source total")
    table9 = [
        {
            "source_row": row,
            "label": cells[("Table9", f"A{row}")],
            "cases_B_C_D_male_female_persons": read("Table9", row, "BCD"),
            "published_percent_F_G_H_male_female_persons": read("Table9", row, "FGH"),
        }
        for row in range(4, 8)
    ]
    return {
        "financial_year": "2021-22",
        "venomous_administrative_case_total": total,
        "Table6": table6,
        "Table7": table7,
        "Table9": table9,
        "Table7_C_to_H_meaning": [
            "cases",
            "percent_venomous",
            "percent_all_animal",
            "percent_all_injury",
            "crude_rate",
            "age_standardised_rate",
        ],
        "published_value_representation": "Exact source literals; blank, suppressed and zero stay distinct",
        "suppression_literal": "n.p. ",
        "selected_table_suppression_cells": sum(
            row["value"] == "n.p. " and row["sheet"] in {"Table6", "Table7", "Table9"}
            for row in rows
        ),
        "population_rates_recomputed": False,
        "suppressed_cells_reconstructed": False,
    }


def qualifier() -> Any:
    path = ROOT / QUALIFIER
    if digest(path.read_bytes()) != QUALIFIER_SHA256:
        raise ValueError("qualified source reader changed")
    spec = importlib.util.spec_from_file_location("v01_qualified_source", path)
    if spec is None or spec.loader is None:
        raise ValueError("source reader cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(cache: Path, frozen_protocol_sha256: str = PROTOCOL_SHA256) -> Result:
    protocol = (ROOT / FOLDER / "n1.json").read_bytes()
    if frozen_protocol_sha256 != PROTOCOL_SHA256 or digest(protocol) != PROTOCOL_SHA256:
        raise ValueError("analysis protocol changed")
    source = qualifier()
    raw_manifest = (ROOT / source.MANIFEST).read_bytes()
    if digest(raw_manifest) != source.MANIFEST_SHA256:
        raise ValueError("source manifest changed")
    originals: dict[str, bytes] = {}
    inventory: list[Result] = []
    for item in json.loads(raw_manifest)["objects"]:
        if item["kind"] != "external_source":
            continue
        raw = (cache / item["cache_path"]).read_bytes()
        if len(raw) != item["size_bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("original source identity differs from manifest")
        originals[item["cache_path"]] = raw
        inventory.append({key: item[key] for key in ("path_in_repo", "size_bytes", "sha256")})
    tables = {
        name: list(
            csv.DictReader(io.StringIO(originals[source.SOURCE + name + ".csv"].decode("utf-8")))
        )
        for name in (
            "combined",
            "labs",
            "treatments",
            "test_catalog",
            "case_authentication_syndrome",
        )
    }
    equivalent = source.workbook_equivalence(
        originals[source.SOURCE + "snakebite_dataset_workbook.xlsx"], tables
    )
    qc, _ = source.clinical(tables)
    aggregate_raw = (ROOT / source.AIHW).read_bytes()
    if digest(aggregate_raw) != source.AIHW_SHA256:
        raise ValueError("AIHW projection changed")
    return {
        "schema_version": 1,
        "analysis": "V01 finite patient ascertainment and separate Australian benchmark",
        "protocol_sha256": PROTOCOL_SHA256,
        "consumer_sha256": digest(Path(__file__).read_bytes()),
        "qualified_reader_sha256": QUALIFIER_SHA256,
        "manifest_sha256": source.MANIFEST_SHA256,
        "originals": inventory,
        "aihw_projection_sha256": source.AIHW_SHA256,
        "workbook_csv_equivalence": equivalent,
        "source_unit_timing_qc": qc,
        "clinical": ascertainment(tables["combined"], tables["labs"]),
        "australia": australian_tables(aggregate_raw),
        "avip_separate_denominator_audit": source.aggregate(
            originals["sources/toxinology/avip-2025/PMC12704875.1.xml"]
        ),
        "private_rows_exported": False,
        "original_source_scripts_executed": False,
        "inference": "Finite descriptive counts; no population tests, confidence intervals or clinical causality",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--frozen-protocol-sha256", required=True)
    args = parser.parse_args()
    result = run(args.cache, args.frozen_protocol_sha256)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
