"""Preserve and count reviewed eAtlas cell literals without patient inference.

This finite-source inventory is separate from the frozen sweating benchmark.
Review compression joins only identical field/value literals. Its projection
does not adjudicate the context of each occurrence, person, report or event.
Private IO uses the existing annotation intake's pinned-reader/output boundary.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, cast

from clinical_annotation_intake import read_pinned_bytes

Record = dict[str, Any]


def encode(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def prepare(raw: bytes, specification: Record) -> tuple[Record, Record, Record]:
    """Return private literal units, private occurrences and aggregate presence."""
    source = specification["source"]
    if len(raw) != source["bytes"] or digest(raw) != source["sha256"]:
        raise ValueError("source identity mismatch")
    reader = csv.DictReader(io.StringIO(raw.decode(source["encoding"])), strict=True)
    headers = reader.fieldnames
    fields = source["fields"]
    if (
        headers is None
        or len(set(headers)) != len(headers)
        or len(fields) != len(set(fields))
        or not {"CSIRO_ID", "EVENT_TYPE", "EVENT_COMMENTS", "PATIENT_COMMENTS", *fields}
        <= set(headers)
    ):
        raise ValueError("duplicate or missing source field")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("ragged source row")
    keys = [row["CSIRO_ID"].strip() for row in rows]
    counts = Counter(row["EVENT_TYPE"] for row in rows)
    if (
        len(rows) != source["rows"]
        or any(not key for key in keys)
        or len(set(keys)) != len(keys)
        or counts != Counter({"sting": source["selected_records"], **source["excluded_types"]})
        or source["selection"] != {"EVENT_TYPE": "sting"}
    ):
        raise ValueError("source inventory mismatch")
    selected = [row for row in rows if row["EVENT_TYPE"] == "sting"]
    units: list[Record] = []
    lookup: dict[tuple[str, str], str] = {}
    field_presence: dict[str, Record] = {}
    for field in fields:
        values = sorted({row[field] for row in selected if row[field].strip()})
        for value in values:
            identity = f"unit-{len(units) + 1:04d}"
            lookup[field, value] = identity
            units.append({"unit_id": identity, "field": field, "text": value})
        nonblank = sum(bool(row[field].strip()) for row in selected)
        field_presence[field] = {
            "source_records": len(selected),
            "nonblank_cells": nonblank,
            "blank_cells": len(selected) - nonblank,
            "distinct_nonblank_literals": len(values),
        }
    if len(units) != specification["expected_review_units"]:
        raise ValueError("review inventory mismatch")
    packet = {
        "schema": "v01-clinical-literal-packet-v1",
        "source_sha256": digest(raw),
        "units": units,
    }
    occurrences = {
        "schema": "v01-clinical-literal-occurrences-v1",
        "packet_sha256": digest(encode(packet)),
        "occurrence_context_reviewed": False,
        "dependence_groups": 1,
        "records": [
            {
                "source_key": row["CSIRO_ID"].strip(),
                "units": {field: lookup.get((field, row[field])) for field in fields},
            }
            for row in selected
        ],
    }
    coverage = {
        "schema": "v01-clinical-literal-coverage-v1",
        "source_sha256": digest(raw),
        "source_records": len(rows),
        "selected_sting_records": len(selected),
        "excluded_source_types": source["excluded_types"],
        "fields": field_presence,
        "review_units": len(units),
        "records_with_comments": sum(
            bool(row["EVENT_COMMENTS"].strip() or row["PATIENT_COMMENTS"].strip())
            for row in selected
        ),
        "clinical_prevalence_estimated": False,
    }
    return packet, occurrences, coverage


def validate_review(packet: Record, review: Record, specification: Record) -> dict[str, Record]:
    """Validate declared labels/spans, not their clinical correctness or provenance."""
    units = {row["unit_id"]: row for row in packet["units"]}
    if (
        len(units) != len(packet["units"])
        or review.get("packet_sha256") != digest(encode(packet))
        or review.get("reference_kind") != "agent_reviewed_cell_literals"
        or not isinstance(review.get("session_id"), str)
        or not review["session_id"].strip()
        or not isinstance(review.get("decisions"), list)
    ):
        raise ValueError("review binding mismatch")
    result: dict[str, Record] = {}
    decision_keys = {"unit_id", "status", "facts", "reason"}
    fact_keys = {
        "domain",
        "assertion",
        "scope",
        "evidence",
        "start",
        "end",
        "subject",
        "temporality",
        "note",
    }
    enums = {
        "domain": "domains",
        "assertion": "assertions",
        "scope": "scopes",
        "subject": "subjects",
        "temporality": "temporalities",
    }
    for raw_decision in review["decisions"]:
        if not isinstance(raw_decision, dict):
            raise ValueError("unexpected decision schema")
        decision = cast(Record, raw_decision)
        if set(decision) != decision_keys:
            raise ValueError("unexpected decision schema")
        identity = decision["unit_id"]
        if not isinstance(identity, str) or identity not in units or identity in result:
            raise ValueError("duplicate or unknown review unit")
        if (
            decision["status"] not in specification["cell_statuses"]
            or not isinstance(decision["reason"], str)
            or not decision["reason"].strip()
            or not isinstance(decision["facts"], list)
            or (decision["status"] == "clinical_content")
            != bool(cast(list[object], decision["facts"]))
        ):
            raise ValueError("invalid cell decision")
        text = units[identity]["text"]
        seen: set[bytes] = set()
        for raw_fact in cast(list[object], decision["facts"]):
            if not isinstance(raw_fact, dict):
                raise ValueError("unexpected fact schema")
            fact = cast(Record, raw_fact)
            if set(fact) != fact_keys:
                raise ValueError("unexpected fact schema")
            if any(fact[key] not in specification[value] for key, value in enums.items()):
                raise ValueError("unsupported fact category")
            start, end = fact["start"], fact["end"]
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(text)
                or text[start:end] != fact["evidence"]
                or not isinstance(fact["note"], str)
                or not fact["note"].strip()
            ):
                raise ValueError("invalid literal evidence span")
            signature = json.dumps(
                {key: value for key, value in fact.items() if key != "note"},
                sort_keys=True,
                ensure_ascii=False,
            ).encode()
            if signature in seen:
                raise ValueError("duplicate fact")
            seen.add(signature)
        result[identity] = decision
    if set(result) != set(units):
        raise ValueError("incomplete review inventory")
    return result


def summarize(
    packet: Record,
    occurrences: Record,
    review: Record,
    specification: Record,
    expected_occurrences_sha256: str,
) -> Record:
    """Count source literals; separate occurrence multiplicity from case truth."""
    decisions = validate_review(packet, review, specification)
    units = {row["unit_id"]: row for row in packet["units"]}
    if (
        digest(encode(occurrences)) != expected_occurrences_sha256
        or occurrences["packet_sha256"] != digest(encode(packet))
        or occurrences["occurrence_context_reviewed"] is not False
        or type(occurrences["dependence_groups"]) is not int
        or occurrences["dependence_groups"] != 1
    ):
        raise ValueError("occurrence binding mismatch")
    fields = set(specification["source"]["fields"])
    field_units: dict[str, Counter[str]] = {field: Counter() for field in fields}
    field_cells: dict[str, Counter[str]] = {field: Counter() for field in fields}
    unit_records: dict[str, set[str]] = defaultdict(set)
    records: set[str] = set()
    for row in occurrences["records"]:
        key = row["source_key"]
        if not isinstance(key, str) or not key or key in records or set(row["units"]) != fields:
            raise ValueError("invalid source occurrence inventory")
        records.add(key)
        for field, identity in row["units"].items():
            if identity is None:
                field_cells[field]["blank"] += 1
                continue
            if identity not in units or units[identity]["field"] != field:
                raise ValueError("cross-field occurrence")
            unit_records[identity].add(key)
            field_cells[field][decisions[identity]["status"]] += 1
    if (
        set(unit_records) != set(units)
        or len(records) != specification["source"]["selected_records"]
    ):
        raise ValueError("missing source occurrences")
    buckets: dict[tuple[str, ...], dict[str, set[str]]] = {}
    for identity, decision in decisions.items():
        field_units[units[identity]["field"]][decision["status"]] += 1
        for fact in decision["facts"]:
            key = (units[identity]["field"],) + tuple(
                fact[name] for name in ("domain", "assertion", "scope", "subject", "temporality")
            )
            bucket = buckets.setdefault(key, {"units": set(), "records": set()})
            bucket["units"].add(identity)
            bucket["records"].update(unit_records[identity])
    return {
        "schema": "v01-reviewed-clinical-literal-summary-v1",
        "packet_sha256": digest(encode(packet)),
        "canonical_review_sha256": digest(encode(review)),
        "source_records": len(records),
        "review_units": len(units),
        "field_unit_status": {key: dict(value) for key, value in sorted(field_units.items())},
        "field_source_cell_status": {
            key: dict(value) for key, value in sorted(field_cells.items())
        },
        "domain_by_source_field": [
            {
                **dict(
                    zip(
                        ("source_field", "domain", "assertion", "scope", "subject", "temporality"),
                        key,
                        strict=True,
                    )
                ),
                "distinct_literal_units": len(bucket["units"]),
                "source_cells": sum(len(unit_records[identity]) for identity in bucket["units"]),
                "source_records_containing_literal": len(bucket["records"]),
            }
            for key, bucket in sorted(buckets.items())
        ],
        "occurrence_context_reviewed": False,
        "dependence_groups": 1,
        "clinical_prevalence_estimated": False,
        "independent_clinical_validation": False,
        "human_workload_estimated": False,
    }


def receive(
    freeze_path: Path,
    expected_freeze_sha256: str,
    specification_path: Path,
    packet_path: Path,
    occurrences_path: Path,
    review_path: Path,
    expected_review_sha256: str,
) -> Record:
    """Consume the reviewed freeze and exact private byte buffers.

    Expected digests come from the caller's reviewed receipts. No outputs or
    private text are written here. Mechanical acceptance is not semantic approval.
    """
    freeze = json.loads(read_pinned_bytes(freeze_path, expected_freeze_sha256))
    if (
        freeze["schema"] != "v01-clinical-information-audit-freeze-v1"
        or freeze["status"] != "frozen_before_new_annotation"
    ):
        raise ValueError("unfrozen clinical inventory")
    specification = json.loads(read_pinned_bytes(specification_path, freeze["protocol_sha256"]))
    packet = json.loads(read_pinned_bytes(packet_path, freeze["inputs"]["packet.json"]))
    occurrences = json.loads(
        read_pinned_bytes(occurrences_path, freeze["inputs"]["occurrences.json"])
    )
    review = json.loads(read_pinned_bytes(review_path, expected_review_sha256))
    result = summarize(
        packet, occurrences, review, specification, freeze["inputs"]["occurrences.json"]
    )
    result["input_bindings"] = {
        "freeze_sha256": expected_freeze_sha256,
        "protocol_sha256": freeze["protocol_sha256"],
        "packet_sha256": freeze["inputs"]["packet.json"],
        "occurrences_sha256": freeze["inputs"]["occurrences.json"],
        "review_sha256": expected_review_sha256,
    }
    return result
