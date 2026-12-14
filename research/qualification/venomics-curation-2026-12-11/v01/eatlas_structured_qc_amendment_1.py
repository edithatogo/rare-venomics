#!/usr/bin/env python3
"""Private allowlist-only structural QC; never emit source rows or free text."""

import calendar
import collections
import csv
import datetime
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROTOCOL = BASE / "eatlas-structured-qc-protocol-amendment-1.json"
EXPECTED_PROTOCOL = "b6a8cc3989325e2f29f3f5f5a10a8ec90889518d94a72e0705a566faad12f510"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def integer(value):
    value = value.strip()
    if re.fullmatch(r"[+-]?\d+(?:\.0+)?", value, flags=re.ASCII):
        return int(value.split(".")[0])
    return None


def component(value, low, high):
    if not value.strip():
        return "blank"
    if value.strip().lower() in {"null", "na", "n/a", "nan", "unknown"}:
        return "null_like"
    number = integer(value)
    if number is None:
        return "noninteger_literal"
    if number == 0:
        return "zero"
    return "in_range" if low <= number <= high else "out_of_range"


def precision(value, present=True):
    if not present:
        return "field_absent"
    v = value.strip().upper()
    if v in {"Y", "YES"}:
        return "affirmative"
    if v in {"N", "NO"}:
        return "negative"
    return "blank" if not v else "other"


def clock(value):
    v = value.strip()
    if not v:
        return "blank"
    if v.lower() in {"null", "na", "n/a", "nan", "unknown"}:
        return "null_like"
    match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?", v, flags=re.ASCII)
    if not match:
        return "other_literal"
    h, m, s = map(int, (match[1], match[2], match[3] or "0"))
    if h > 23 or m > 59 or s > 59:
        return "invalid_clock"
    return "zero_clock" if (h, m, s) == (0, 0, 0) else "valid_nonzero_clock"


def month(value):
    v = value.strip().lower()
    mapping = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
    mapping.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
    mapping["sept"] = 9
    return mapping.get(v, integer(value))


def month_status(value):
    if integer(value) is not None:
        return component(value, 1, 12)
    return "recognised_month_name" if month(value) is not None else component(value, 1, 12)


def date_status(row):
    parts = [integer(row["YEAR"]), month(row["MONTH"]), integer(row["DAY"])]
    if any(v is None for v in parts):
        return "noninteger_or_missing_component"
    try:
        datetime.date(*parts)
        return "valid_calendar_tuple"
    except ValueError:
        return "invalid_calendar_tuple"


def safe_category(value, domain):
    v = value.strip().lower()
    return v if v in domain else "blank" if not v else "other"


def count_number(value):
    if not value.strip():
        return "blank"
    if value.strip().lower() in {"null", "na", "n/a", "nan", "unknown"}:
        return "null_like"
    v = integer(value)
    if v is None:
        return "other_literal"
    return "positive_integer" if v > 0 else "zero" if v == 0 else "negative_integer"


def profile(rows, fields):
    by_event = {}
    for event in sorted(
        {safe_category(r["EVENT_TYPE"], {"sting", "specimen", "salp"}) for r in rows}
    ):
        selected = [
            r
            for r in rows
            if safe_category(r["EVENT_TYPE"], {"sting", "specimen", "salp"}) == event
        ]
        result = {"source_records": len(selected)}
        result["date_components"] = {
            key: dict(
                sorted(
                    collections.Counter(
                        month_status(r[key]) if key == "MONTH" else component(r[key], low, high)
                        for r in selected
                    ).items()
                )
            )
            for key, low, high in [("YEAR", 1, 9999), ("MONTH", 1, 12), ("DAY", 1, 31)]
        }
        result["source_declared_year_extent"] = dict(
            sorted(
                collections.Counter(
                    "within_1883_2017"
                    if integer(r["YEAR"]) is not None and 1883 <= integer(r["YEAR"]) <= 2017
                    else "outside_or_unusable"
                    for r in selected
                ).items()
            )
        )
        result["calendar_tuple_validity"] = dict(
            sorted(collections.Counter(date_status(r) for r in selected).items())
        )
        result["date_precision"] = dict(
            sorted(
                collections.Counter(
                    precision(r.get("EXACT_DATE", ""), "EXACT_DATE" in fields) for r in selected
                ).items()
            )
        )
        result["time_precision"] = dict(
            sorted(
                collections.Counter(
                    precision(r.get("EXACT_TIME", ""), "EXACT_TIME" in fields) for r in selected
                ).items()
            )
        )
        result["clock_literal"] = dict(
            sorted(collections.Counter(clock(r["TIME"]) for r in selected).items())
        )
        result["calendar_validity_by_precision"] = dict(
            sorted(
                collections.Counter(
                    precision(r.get("EXACT_DATE", ""), "EXACT_DATE" in fields)
                    + "|"
                    + date_status(r)
                    for r in selected
                ).items()
            )
        )
        result["clock_validity_by_precision"] = dict(
            sorted(
                collections.Counter(
                    precision(r.get("EXACT_TIME", ""), "EXACT_TIME" in fields)
                    + "|"
                    + clock(r["TIME"])
                    for r in selected
                ).items()
            )
        )
        result["sex_domain"] = dict(
            sorted(
                collections.Counter(
                    safe_category(r["SEX"], {"m", "f", "male", "female", "unknown", "u"})
                    for r in selected
                ).items()
            )
        )
        result["data_code_domain"] = dict(
            sorted(
                collections.Counter(
                    safe_category(
                        r["DATA_CODE"], {"open", "public", "unrestricted", "restricted", "private"}
                    )
                    for r in selected
                ).items()
            )
        )
        if "NUMBER_STINGS" in fields:
            result["number_stings_literal_class"] = dict(
                sorted(
                    collections.Counter(count_number(r["NUMBER_STINGS"]) for r in selected).items()
                )
            )
        if "LOCATION_ACCURACY" in fields:
            result["location_accuracy_literal_class"] = dict(
                sorted(
                    collections.Counter(
                        "documented_code"
                        if integer(r["LOCATION_ACCURACY"]) in {0, 1, 2}
                        else "blank"
                        if not r["LOCATION_ACCURACY"].strip()
                        else "other"
                        for r in selected
                    ).items()
                )
            )
        by_event[event] = result
    identifiers = collections.Counter(r["CSIRO_ID"].strip() for r in rows)
    collision_fields = sorted(
        set(fields).intersection(
            {
                "EVENT_TYPE",
                "YEAR",
                "MONTH",
                "DAY",
                "TIME",
                "EXACT_DATE",
                "EXACT_TIME",
                "SEX",
                "NUMBER_STINGS",
                "LOCATION_ACCURACY",
                "DATA_CODE",
            }
        )
    )
    projections = collections.Counter(
        tuple(r.get(k, "").strip() for k in collision_fields) for r in rows
    )
    duplicate_sizes = [n for n in projections.values() if n > 1]
    return {
        "source_records": len(rows),
        "blank_source_keys": identifiers.get("", 0),
        "distinct_nonblank_source_keys": len(identifiers) - (1 if "" in identifiers else 0),
        "repeated_nonblank_source_key_groups": sum(
            1 for k, n in identifiers.items() if k and n > 1
        ),
        "by_source_event_type": by_event,
        "allowlisted_projection_collisions": {
            "fields": collision_fields,
            "groups": len(duplicate_sizes),
            "source_records_in_groups": sum(duplicate_sizes),
            "interpretation": "Equality of a deliberately incomplete projection. Not duplicate events/persons, not deduplication, no merged entities.",
        },
    }


def read_selected(source, allowlist):
    raw = (BASE / source["path"]).read_bytes()
    assert digest(raw) == source["sha256"], "Source hash mismatch"
    assert len(raw) == source["bytes"], "Source size mismatch"
    if "member" in source:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert archive.testzip() is None, "Archive CRC failure"
            raw = archive.read(source["member"])
        assert digest(raw) == source["member_sha256"], "CSV member hash mismatch"
    text = raw.decode(source["encoding"], errors="strict")
    if source["encoding"] == "cp1252":
        assert text.encode("cp1252") == raw, "Nonlossless decode"
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader)
    assert len(set(header)) == len(header), "Repeated column names"
    selected = [(i, x) for i, x in enumerate(header) if x in allowlist]
    rows = []
    for row in reader:
        assert len(row) == len(header), "CSV width mismatch"
        rows.append({name: row[i] for i, name in selected})
    return rows, header


def normalized(field, value):
    if field in {"YEAR", "MONTH", "DAY"}:
        n = integer(value)
        return str(n) if n is not None else value.strip()
    return value.strip()


def main():
    raw_protocol = PROTOCOL.read_bytes()
    assert digest(raw_protocol) == EXPECTED_PROTOCOL, "Protocol changed after freeze"
    protocol = json.loads(raw_protocol)
    # Minimal meaningful checks guard against inventing precision and missing-value coercion.
    assert precision("") == "blank"
    assert precision("N") == "negative"
    assert component("", 1, 12) == "blank"
    assert component("0", 1, 12) == "zero"
    assert date_status({"YEAR": "2000", "MONTH": "2", "DAY": "29"}) == "valid_calendar_tuple"
    assert date_status({"YEAR": "1900", "MONTH": "2", "DAY": "29"}) == "invalid_calendar_tuple"
    assert clock("00:00") == "zero_clock"
    assert clock("24:30") == "invalid_clock"
    assert month("September") == month("Sept") == month("9") == 9
    assert month("Spring") is None
    allowlist = set(protocol["allowlist"])
    loaded = [read_selected(s, allowlist) for s in protocol["inputs"]]
    expanded, historical = loaded[0][0], loaded[1][0]
    e = {r["CSIRO_ID"].strip(): r for r in expanded}
    h = {r["CSIRO_ID"].strip(): r for r in historical}
    shared = sorted(set(e) & set(h))
    comparison = {
        "shared_source_keys": len(shared),
        "historical_only": len(set(h) - set(e)),
        "expanded_only": len(set(e) - set(h)),
        "fields": {},
    }
    for field in ["EVENT_TYPE", "YEAR", "MONTH", "DAY", "TIME", "SEX", "DATA_CODE"]:
        a = sum(e[k][field].strip() == h[k][field].strip() for k in shared)
        b = sum(normalized(field, e[k][field]) == normalized(field, h[k][field]) for k in shared)
        comparison["fields"][field] = {
            "exact_trimmed_equal": a,
            "exact_trimmed_different": len(shared) - a,
            "numeric_normalized_equal": b,
            "numeric_normalized_different": len(shared) - b,
        }
    comparison["changed_day_categories"] = dict(
        sorted(
            collections.Counter(
                component(h[k]["DAY"], 1, 31)
                + "->"
                + component(e[k]["DAY"], 1, 31)
                + "|expanded_date_precision="
                + precision(e[k].get("EXACT_DATE", ""))
                for k in shared
                if e[k]["DAY"].strip() != h[k]["DAY"].strip()
            ).items()
        )
    )
    comparison["changed_time_categories"] = dict(
        sorted(
            collections.Counter(
                clock(h[k]["TIME"])
                + "->"
                + clock(e[k]["TIME"])
                + "|expanded_time_precision="
                + precision(e[k].get("EXACT_TIME", ""))
                for k in shared
                if e[k]["TIME"].strip() != h[k]["TIME"].strip()
            ).items()
        )
    )
    comparison["interpretation"] = (
        "Exact same-record-key source-version comparison only. No personal/event linkage; no truncated-name mappings; no corrections imposed."
    )
    output = {
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": EXPECTED_PROTOCOL,
        "script_sha256": digest(Path(__file__).read_bytes()),
        "completed_at_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "private_only": True,
        "patient_narratives_inspected": False,
        "person_event_linkage_performed": False,
        "clinical_effects_fitted": False,
        "scientific_admission": False,
        "inputs": protocol["inputs"],
        "expanded": profile(*loaded[0]),
        "historical_service": profile(*loaded[1]),
        "version_comparison": comparison,
        "limitations": [
            "Parsing CSV bytes necessarily decodes the source; nonallowlisted values are immediately discarded and never inspected, interpreted or exported.",
            "Syntactically complete calendar values do not establish an exact event date; source flags and unparsed date-range fields remain separate.",
            "Source NUMBER_STINGS is not a count of people; record keys and projection equality do not identify unique events or patients.",
            "Public aggregate reuse requires separate disclosure/source review; this output remains private.",
            "Historical original workbook identity remains unresolved; public service projection cannot recover truncated attributes.",
        ],
    }
    (BASE / "eatlas-structured-qc-results-amendment-1.private.json").write_text(
        json.dumps(output, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "expanded_source_records": len(expanded),
                "historical_service_records": len(historical),
                "version_comparison": comparison,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
