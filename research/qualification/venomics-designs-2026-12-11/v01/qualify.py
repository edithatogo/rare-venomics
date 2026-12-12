"""Audit pinned V01 source units/timing and aggregate denominators; never fit a model.

Uses existing bounded XLSX readers and stdlib only. Original source scripts remain
inert. Optional relative-time tables must be written outside this repository.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import platform
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

MANIFEST = "research/releases/2026-12-11-v01-public-sources/manifest.json"
MANIFEST_SHA256 = "0405a864a5fd282011dbbc5d1f9bd3625bb1fcc20cd180d50d06d75405f8b29e"
SOURCE = "sources/toxinology/ncsbc-24753265-v2/"
CODE = "Standardized Test Code (custom abbreviation)"
RELATIVE = "Relative Bite Time (hours)"
CENSOR = "Censoring Type (left/right/none)"
AIHW = "research/releases/2026-12-10-v01-aihw-animals/aihw-animals-2021-22-aggregate-cells.csv"
AIHW_SHA256 = "65e5d6a91dd70324223b734247a98312a46554a348d69df8806a22be19a8b349"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def indexed(rows, fields):
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if any(not value for value in key) or key in result:
            raise ValueError("missing or duplicated source key")
        result[key] = row
    return result


def event_time(event, admission, discharge, delay, stored):
    """Calculate local relative hours; never reconstruct actual dates or a timezone."""
    at, start, end = map(datetime.fromisoformat, (event, admission, discharge))
    if any(t.tzinfo is not None for t in (at, start, end)):
        raise ValueError("unexpected timezone in source-local timestamps")
    elapsed = (at - start).total_seconds() / 3600
    return {
        "admission_hours": elapsed,
        "bite_hours": elapsed + float(delay),
        "stored_relative_difference_seconds": abs((elapsed + float(delay) - float(stored)) * 3600),
        "window": "before_admission"
        if at < start
        else "after_discharge"
        if at > end
        else "inpatient",
    }


def self_check():
    start, end = "2026-01-01 12:00:00", "2026-01-02 12:00:00"
    assert event_time(start, start, end, "2", "2")["admission_hours"] == 0
    assert event_time(end, start, end, "2", "26")["window"] == "inpatient"
    assert event_time("2026-01-02 12:00:01", start, end, "2", "26")["window"] == "after_discharge"
    assert event_time(start, start, end, "2", "3")["stored_relative_difference_seconds"] == 3600
    try:
        indexed([{"k": "duplicate"}, {"k": "duplicate"}], ["k"])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate patient keys were admitted")


def workbook_equivalence(raw, tables):
    sys.path.insert(0, str(ROOT / "scripts"))
    from lysosomal_workbook_design import iter_rows, prepare

    comparisons = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as book:
        targets, strings = prepare(book)
        if set(targets) != set(tables):
            raise ValueError("unexpected workbook sheet family")
        properties = ET.fromstring(book.read("xl/workbook.xml")).find("{*}workbookPr")
        if properties is not None and properties.get("date1904") not in (None, "0", "false"):
            raise ValueError("unexpected Excel date origin")
        for name, rows in tables.items():
            headers = list(rows[0])
            cells = list(iter_rows(book, targets[name], strings))
            mismatches = formulas = 0
            max_date_difference = 0.0
            for position, (_, values) in enumerate(cells):
                reference = headers if position == 0 else list(rows[position - 1].values())
                for column, expected in enumerate(reference, 1):
                    kind, value, formula = values.get(column, ("text", "", None))
                    formulas += int(formula is not None)
                    if position and "Timestamp" in headers[column - 1] and kind == "n":
                        actual = datetime(1899, 12, 30) + timedelta(days=float(value))
                        difference = abs(
                            (actual - datetime.fromisoformat(expected)).total_seconds()
                        )
                        max_date_difference = max(max_date_difference, difference)
                        mismatches += difference > 0.5
                    elif kind == "n":
                        mismatches += not math.isclose(
                            float(value), float(expected), rel_tol=1e-12, abs_tol=1e-12
                        )
                    else:
                        mismatches += (value or "") != expected
            if len(cells) != len(rows) + 1 or mismatches or formulas:
                raise ValueError("workbook/CSV equivalence failed")
            comparisons[name] = {
                "rows": len(rows),
                "columns": len(headers),
                "mismatches": mismatches,
                "formula_cells": formulas,
                "maximum_timestamp_display_difference_seconds": max_date_difference,
            }
    return comparisons


def clinical(tables):
    people = {key[0]: row for key, row in indexed(tables["combined"], ["Patient ID"]).items()}
    cases = {
        key[0]: row
        for key, row in indexed(tables["case_authentication_syndrome"], ["patient_id"]).items()
    }
    catalog = {
        key[0]: row
        for key, row in indexed(tables["test_catalog"], ["Standardized Test Code"]).items()
    }
    if people.keys() != cases.keys():
        raise ValueError("case and patient keys differ")
    indexed(tables["labs"], ["Sample ID", CODE])
    indexed(tables["treatments"], ["Patient ID", "Record ID"])
    samples = defaultdict(set)
    sample_times = defaultdict(set)
    sample_bite_times = defaultdict(set)
    lab_counts, tx_counts = Counter(), Counter()
    interval_counts, relative_error = {}, {}
    private, cohort = {}, {}
    availability = {
        label: defaultdict(set) for label in ("0_24h", "24_48h", "48_72h", "72_168h", "inpatient")
    }
    marker_times = defaultdict(lambda: defaultdict(set))
    duplicate_patient_analyte_time = Counter()
    same_time_values = defaultdict(set)
    for name, stamp, key in (
        ("labs", "Collection Timestamp", "Sample ID"),
        ("treatments", "Start Timestamp", "Record ID"),
    ):
        result, errors, windows = [], [], Counter()
        cohort[name] = Counter()
        for row in tables[name]:
            patient = people[row["Patient ID"]]
            original = int(row["Patient ID"][1:]) <= 68
            cohort[name]["original_68" if original else "added_48"] += 1
            timing = event_time(
                row[stamp],
                patient["Admission Timestamp"],
                patient["Discharge Timestamp"],
                patient["Bite-to-Admission Delay (hours)"],
                row[RELATIVE],
            )
            windows[timing["window"]] += 1
            errors.append(timing["stored_relative_difference_seconds"])
            result.append(
                {
                    "patient_id": row["Patient ID"],
                    "record_key": row[key],
                    "analyte": row.get(CODE, ""),
                    "admission_hours": timing["admission_hours"],
                    "bite_hours": timing["bite_hours"],
                    "care_window": timing["window"],
                    "timestamp_semantics": "recorded_laboratory_time_not_verified_venepuncture"
                    if name == "labs"
                    else "recorded_treatment_start_not_verified_administration",
                }
            )
            if name == "labs":
                lab_counts[row["Patient ID"]] += 1
                if (
                    row[CODE] not in catalog
                    or row["Gender"] != patient["Gender"]
                    or row["Age"] != patient["Age"]
                ):
                    raise ValueError("laboratory metadata linkage failed")
                samples[row[key]].add(row["Patient ID"])
                sample_times[row[key]].add(row[stamp])
                sample_bite_times[row[key]].add(float(row[RELATIVE]))
                duplicate_patient_analyte_time[(row["Patient ID"], row[CODE], row[stamp])] += 1
                same_time_values[(row["Patient ID"], row[CODE], row[stamp])].add(
                    (row["Value"], row["Unit"], row[CENSOR])
                )
                if timing["window"] == "inpatient" and row[CODE] in {"FIB", "INR", "DD"}:
                    availability["inpatient"][row[CODE]].add(row["Patient ID"])
                    marker_times[row["Patient ID"]][row[CODE]].add(row[stamp])
                    for label, lower, upper in (
                        ("0_24h", 0, 24),
                        ("24_48h", 24, 48),
                        ("48_72h", 48, 72),
                        ("72_168h", 72, 168),
                    ):
                        if lower <= timing["admission_hours"] < upper:
                            availability[label][row[CODE]].add(row["Patient ID"])
            else:
                tx_counts[row["Patient ID"]] += 1
        if max(errors) > 1:
            raise ValueError("relative time differs by more than one second")
        private[name] = result
        interval_counts[name] = dict(windows)
        relative_error[name] = max(errors)
    if any(len(owners) != 1 for owners in samples.values()):
        raise ValueError("sample ID assigned to multiple patients")
    patient_rows, los_errors, delay_errors = [], 0, 0
    for key, row in people.items():
        hours = (
            datetime.fromisoformat(row["Discharge Timestamp"])
            - datetime.fromisoformat(row["Admission Timestamp"])
        ).total_seconds() / 3600
        if hours < 0:
            raise ValueError("discharge precedes admission")
        los_errors += math.ceil(hours / 24) != int(row["Length of Stay (days)"])
        delay_errors += Decimal(row["Bite-to-Admission Delay (hours)"]) != Decimal(
            row["Time from bite to admission (hours)"]
        )
        patient_rows.append(
            {
                "patient_id": key,
                "source_reported_unit": "one_hospitalized_patient_one_admission_record",
                "cohort": "original_68" if int(key[1:]) <= 68 else "added_48",
                "reported_bite_to_admission_hours": row["Bite-to-Admission Delay (hours)"],
                "elapsed_hospital_hours": hours,
                "rounded_up_los_days": math.ceil(hours / 24),
                "laboratory_record_count": lab_counts[key],
                "treatment_record_count": tx_counts[key],
            }
        )
    if los_errors or delay_errors:
        raise ValueError("length of stay or legacy delay duplication mismatch")
    private["patients"] = patient_rows
    tx_signatures = Counter(
        tuple(row[k] for k in row if k != "Record ID") for row in tables["treatments"]
    )
    after = [row for row in private["labs"] if row["care_window"] == "after_discharge"]
    available = {}
    for name, codes in availability.items():
        available[name] = {code: len(codes[code]) for code in ("FIB", "INR", "DD")}
        available[name]["all_three_available"] = len(
            set.intersection(*(codes[code] for code in ("FIB", "INR", "DD")))
        )
        lower = {"0_24h": 0, "24_48h": 24, "48_72h": 48, "72_168h": 72, "inpatient": 0}[name]
        available[name]["patients_still_inpatient_at_window_start"] = sum(
            row["elapsed_hospital_hours"] >= lower for row in patient_rows
        )
    numeric = [row for row in tables["labs"] if row["Value"] != "-----"]
    if any(not Decimal(row["Value"]).is_finite() for row in numeric):
        raise ValueError("non-finite numeric laboratory value")
    summary = {
        "patient_rows": len(people),
        "case_rows": len(cases),
        "patients_with_labs": len(lab_counts),
        "patients_with_treatments": len(tx_counts),
        "source_reported_original_and_added_patients": dict(
            Counter(row["cohort"] for row in patient_rows)
        ),
        "laboratory_records": len(tables["labs"]),
        "sample_ids": len(samples),
        "treatment_records": len(tables["treatments"]),
        "analytes": len(catalog),
        "keys_unique_and_foreign_keys_complete": True,
        "age_sex_agree_in_all_lab_records": True,
        "cohort_record_counts": cohort,
        "sample_ids_with_multiple_timestamps": sum(len(x) > 1 for x in sample_times.values()),
        "sample_ids_with_relative_time_spread_gt_one_second": sum(
            (max(x) - min(x)) * 3600 > 1 for x in sample_bite_times.values()
        ),
        "patient_analyte_time_keys_with_multiple_sample_ids": sum(
            count > 1 for count in duplicate_patient_analyte_time.values()
        ),
        "same_time_multisample_keys_with_disagreeing_value_unit_or_censor": sum(
            len(values) > 1 for values in same_time_values.values()
        ),
        "same_time_disagreement_keys_for_selected_markers": dict(
            Counter(
                key[1]
                for key, values in same_time_values.items()
                if key[1] in {"FIB", "INR", "DD"} and len(values) > 1
            )
        ),
        "length_of_stay_matches_ceiling_elapsed_days": los_errors == 0,
        "legacy_admission_delay_columns_identical": delay_errors == 0,
        "relative_time_tolerance_seconds": 1,
        "maximum_relative_time_discrepancy_seconds": relative_error,
        "care_window_records": interval_counts,
        "postdischarge_laboratory_patients": len({row["patient_id"] for row in after}),
        "postdischarge_laboratory_samples": len({row["record_key"] for row in after}),
        "numeric_lab_records": len(numeric),
        "missing_result_records": len(tables["labs"]) - len(numeric),
        "selected_coagulation_marker_missing_numeric_records": sum(
            row["Value"] == "-----" for row in tables["labs"] if row[CODE] in {"FIB", "INR", "DD"}
        ),
        "censoring_counts": dict(
            Counter(row[CENSOR] or "metadata_blank" for row in tables["labs"])
        ),
        "censored_values_equal_stated_boundaries": all(
            Decimal(row["Value"]) == Decimal(row["Reporting Limit / Threshold"])
            for row in numeric
            if row[CENSOR]
        ),
        "blank_unit_records_by_analyte": dict(
            Counter(row[CODE] for row in tables["labs"] if not row["Unit"])
        ),
        "catalog_populated_loinc_count": sum(bool(row["LOINC Code"]) for row in catalog.values()),
        "catalog_unmapped_local_codes": sorted(
            code for code, row in catalog.items() if not row["LOINC Code"]
        ),
        "potential_duplicate_treatment_signature_groups": sum(
            count > 1 for count in tx_signatures.values()
        ),
        "potential_duplicate_treatment_excess_records": sum(
            count - 1 for count in tx_signatures.values()
        ),
        "missing_patient_fields_blank_or_NA": {
            field: sum(row[field] in ("", "NA") for row in people.values())
            for field in next(iter(people.values()))
            if any(row[field] in ("", "NA") for row in people.values())
        },
        "no_prehospital_intervention_documented_label_count": sum(
            row["Pre-hospital Management"] == "None" for row in people.values()
        ),
        "coagulation_measurement_availability_by_admission_clock": available,
        "patients_with_all_three_markers_at_same_inpatient_timestamp": sum(
            bool(set.intersection(*(times[code] for code in ("FIB", "INR", "DD"))))
            for times in marker_times.values()
        ),
        "source_species_specific_permission_counts_not_independent_validation": dict(
            Counter(row["species_specific_inference_allowed"] for row in cases.values())
        ),
    }
    return summary, private


def aggregate(raw):
    document = ET.fromstring(raw)
    tables = {
        table.get("id").rsplit(".", 1)[-1]: [
            [" ".join("".join(cell.itertext()).split()) for cell in row]
            for row in table.findall(".//tr")
        ]
        for table in document.findall(".//table-wrap")
    }

    def number(value):
        return int(value.replace(",", ""))

    total = number(tables["t001"][1][3])
    states = sum(number(row[1]) for row in tables["t003"][1:9])
    remoteness = sum(number(row[1]) for row in tables["t003"][10:])
    coded, toxic, antivenom = (number(tables["t004"][-1][i]) for i in (1, 3, 5))
    return {
        "published_tables": len(tables),
        "unit": "published_NHMD_hospital_separation_aggregate_not_unique_person",
        "reference_years": [2002, 2020],
        "table1_cohort_total": total,
        "table2_sex_sum": sum(number(x) for x in tables["t001"][1][1:3]),
        "table2_age_sum": sum(number(row[5]) for row in tables["t002"][2:8]),
        "table3_state_sum": states,
        "table3_state_residual_against_overall_total": total - states,
        "table3_remoteness_sum": remoteness,
        "table3_remoteness_residual_against_overall_total": total - remoteness,
        "table3_caption_rate_vs_columns_count_mismatch": True,
        "table4_coded_cases_A": coded,
        "table4_toxic_effect_B": toxic,
        "table4_antivenom_C": antivenom,
        "table4_A_residual_against_overall_total": total - coded,
        "arithmetic_percent_C_over_A": 100 * antivenom / coded,
        "arithmetic_percent_C_over_B": 100 * antivenom / toxic,
        "arithmetic_percent_C_over_overall_total": 100 * antivenom / total,
        "table6_is_code_dictionary": True,
        "new_population_rates_or_trend_models_fitted": False,
        "residuals_are_unexplained_source_denominator_differences_not_imputed_missing_people": True,
    }


def aihw_aggregate():
    raw = (ROOT / AIHW).read_bytes()
    if digest(raw) != AIHW_SHA256:
        raise ValueError("AIHW aggregate projection changed")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    cells = indexed(rows, ["sheet", "cell"])

    def value(sheet, cell):
        return cells[(sheet, cell)]["value"]

    # Explicit parent rows avoid double-counting their indented animal subcategories.
    family = [3, 14, 21, 29, 31, 33, 39, 46, 48, 50, 52]
    parents = [
        {
            "source_cell": f"Table7!C{row}",
            "label": value("Table7", f"A{row}"),
            "count": int(value("Table7", f"C{row}")),
        }
        for row in family
    ]
    parents.append(
        {
            "source_cell": "Table7!C27",
            "label": value("Table7", "B27"),
            "count": int(value("Table7", "C27")),
        }
    )
    total = int(value("Table6", "E20"))
    if sum(row["count"] for row in parents) != total or int(value("Table2", "I15")) != total:
        raise ValueError("selected AIHW venomousness subtotal is inconsistent")
    return {
        "projection": AIHW,
        "projection_sha256": AIHW_SHA256,
        "projection_cells": len(rows),
        "hub_revision": "c0c1c8816aa0f101a3cc147c472592c884ad8210",
        "financial_year": "2021-22",
        "unit": "published_injury_hospitalisation_cases_under_AIHW_exclusions_not_unique_people",
        "venomous_case_count": total,
        "selected_mutually_exclusive_published_categories": parents,
        "source_crude_rate_per_100000": value("Table6", "M20"),
        "source_poisoning_or_toxic_effect_count": int(value("Table9", "D4")),
        "suppression_markers_retained_and_never_reconstructed": sum(
            row["value"] == "n.p. " for row in rows
        ),
        "scientific_analysis_fitted": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--private-out", type=Path)
    args = parser.parse_args()
    self_check()
    raw_manifest = (ROOT / MANIFEST).read_bytes()
    if digest(raw_manifest) != MANIFEST_SHA256:
        raise ValueError("source manifest identity changed")
    original, inventory = {}, []
    for item in json.loads(raw_manifest)["objects"]:
        if item["kind"] != "external_source":
            continue
        raw = (args.cache / item["cache_path"]).read_bytes()
        if len(raw) != item["size_bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("source identity differs from reviewed manifest")
        original[item["cache_path"]] = raw
        inventory.append({key: item[key] for key in ("path_in_repo", "size_bytes", "sha256")})
    names = ("combined", "labs", "treatments", "test_catalog", "case_authentication_syndrome")
    tables = {
        name: list(csv.DictReader(io.StringIO(original[SOURCE + name + ".csv"].decode("utf-8"))))
        for name in names
    }
    equivalence = workbook_equivalence(original[SOURCE + "snakebite_dataset_workbook.xlsx"], tables)
    summary, private = clinical(tables)
    receipt = {
        "schema_version": 1,
        "record_type": "v01_unit_timing_and_aggregate_qualification",
        "review_date": "2026-12-11",
        "source_base_revision": "d09702ba4de6bfa8e853c80622bd8f31a471a50e",
        "python": platform.python_version(),
        "script_sha256": digest(Path(__file__).read_bytes()),
        "manifest": MANIFEST,
        "manifest_sha256": MANIFEST_SHA256,
        "hub_original_revision": "5d6bc611a16e39b061c670f60611a05a3b187afe",
        "sources": inventory,
        "workbook_csv_equivalence": equivalence,
        "clinical": summary,
        "australian_aggregate": aggregate(
            original["sources/toxinology/avip-2025/PMC12704875.1.xml"]
        ),
        "aihw_aggregate": aihw_aggregate(),
        "self_checks": "passed: relative origin, interval endpoint, follow-up retention, timing mismatch and duplicate-key rejection",
        "source_scripts_executed": False,
        "inferential_fits": False,
        "n1_frozen": False,
        "private_relative_tables": [],
    }
    if args.private_out:
        folder = args.private_out.resolve()
        if folder == ROOT or ROOT in folder.parents:
            raise ValueError("patient-derived outputs must remain outside the repository")
        folder.mkdir(parents=True, exist_ok=True)
        for name, rows in private.items():
            path = folder / (name + "-relative.csv")
            with path.open("x", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            receipt["private_relative_tables"].append(
                {
                    "name": path.name,
                    "rows": len(rows),
                    "size_bytes": path.stat().st_size,
                    "sha256": digest(path.read_bytes()),
                }
            )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "qualified_for_design_review",
                "patients": summary["patient_rows"],
                "inferential_fits": False,
            }
        )
    )


if __name__ == "__main__":
    main()
