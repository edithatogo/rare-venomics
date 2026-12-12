"""Compare literal field presence in two pinned eAtlas CSV originals.

Only source keys, closed event-type categories and presence booleans are retained
for the source-version join. No clinical value, narrative, person/event linkage
or semantic interpretation is returned. The expected protocol digest must come
from independent review.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict, cast

from model_eval import verify_artifact

_SOURCE_KINDS = {
    "original_2017_csv": "original_published_csv",
    "expanded_2018_csv": "expanded_original_csv",
}
_State = Literal["absent_column", "present_blank", "present_literal"]
_STATES: tuple[_State, ...] = ("absent_column", "present_blank", "present_literal")
_EVENT_TYPES = {"sting", "specimen", "salp"}
_FLAGS = (
    "scientific_admission",
    "clinical_effects_fitted",
    "public_row_redistribution",
)
_COMPARISON = {
    "shared_record_identifiers",
    "original_only_record_identifiers",
    "expanded_only_record_identifiers",
}


@dataclass(frozen=True)
class _Snapshot:
    kind: str
    size: int
    sha256: str
    headers: tuple[str, ...]
    rows: int
    event_counts: dict[str, int]


@dataclass(frozen=True)
class _Presence:
    rows: dict[str, tuple[bool, ...]]
    event_types: dict[str, str]


class _PresenceCounts(TypedDict):
    absent_column: int
    present_blank: int
    present_literal: int
    literal_fraction_of_source_records: float | None


class _Segment(TypedDict):
    source_records: int
    fields: dict[str, _PresenceCounts]


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("invalid protocol object")
    return cast(dict[str, object], value)


def _integer(value: object, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError("invalid protocol count")
    return value


def _sha256(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("invalid SHA-256 pin")
    return value


def _counts(value: object, keys: set[str]) -> dict[str, int]:
    fields = _object(value)
    if fields.keys() != keys:
        raise ValueError("unexpected protocol count fields")
    return {key: _integer(count) for key, count in fields.items()}


def _verified_bytes(path: Path, size: int, digest: str) -> bytes:
    try:
        verify_artifact(path, size, digest)
        raw = path.read_bytes()
    except (OSError, ValueError):
        raise ValueError("local artifact identity check failed") from None
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("local artifact changed after verification")
    return raw


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate protocol field")
        result[key] = value
    return result


def _load_protocol(path: Path, expected_sha256: str) -> tuple[dict[str, _Snapshot], dict[str, int]]:
    digest = _sha256(expected_sha256)
    try:
        size = path.stat().st_size
    except OSError:
        raise ValueError("protocol unavailable") from None
    raw = _verified_bytes(path, size, digest)
    try:
        decoded: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (UnicodeError, ValueError):
        raise ValueError("invalid protocol JSON") from None
    protocol = _object(decoded)
    if (
        protocol.keys()
        != {
            "schema",
            "source_key",
            "presence_rule",
            "field_mapping",
            "snapshots",
            "source_version_comparison",
            *_FLAGS,
        }
        or protocol.get("schema") != "v01-eatlas-field-presence-protocol-v1"
    ):
        raise ValueError("unexpected protocol schema or fields")
    if (
        protocol.get("source_key")
        != {"field": "CSIRO_ID", "normalization": "strip_exterior_whitespace"}
        or protocol.get("presence_rule") != "strip_exterior_whitespace_nonempty"
        or protocol.get("field_mapping") != "exact_header_union_no_aliases"
    ):
        raise ValueError("unexpected field-presence policy")
    if any(protocol.get(flag) is not False for flag in _FLAGS):
        raise ValueError("protocol exceeds field-presence scope")
    snapshots = _object(protocol.get("snapshots"))
    if snapshots.keys() != _SOURCE_KINDS.keys():
        raise ValueError("unexpected source snapshot inventory")
    parsed: dict[str, _Snapshot] = {}
    for name, kind in _SOURCE_KINDS.items():
        fields = _object(snapshots[name])
        if fields.keys() != {
            "kind",
            "bytes",
            "sha256",
            "encoding",
            "ordered_headers",
            "row_count",
            "source_event_type_counts",
        }:
            raise ValueError("unexpected source snapshot fields")
        if fields.get("kind") != kind or fields.get("encoding") != "cp1252":
            raise ValueError("unexpected source kind or codec")
        headers = fields.get("ordered_headers")
        if not isinstance(headers, list):
            raise ValueError("invalid ordered source headers")
        values = cast(list[object], headers)
        if not values or any(
            not isinstance(value, str) or not value or value != value.strip() for value in values
        ):
            raise ValueError("invalid ordered source headers")
        names = tuple(cast(list[str], headers))
        if len(set(names)) != len(names) or not {"CSIRO_ID", "EVENT_TYPE"} <= set(names):
            raise ValueError("duplicate or missing required source header")
        rows = _integer(fields.get("row_count"), minimum=1)
        counts = _counts(fields.get("source_event_type_counts"), _EVENT_TYPES)
        if sum(counts.values()) != rows:
            raise ValueError("inconsistent source record counts")
        parsed[name] = _Snapshot(
            kind,
            _integer(fields.get("bytes"), minimum=1),
            _sha256(fields.get("sha256")),
            names,
            rows,
            counts,
        )
    comparison = _counts(protocol.get("source_version_comparison"), _COMPARISON)
    original_rows = parsed["original_2017_csv"].rows
    if comparison != {
        "shared_record_identifiers": original_rows,
        "original_only_record_identifiers": 0,
        "expanded_only_record_identifiers": parsed["expanded_2018_csv"].rows - original_rows,
    }:
        raise ValueError("inconsistent source containment contract")
    return parsed, comparison


def _receive_presence(path: Path, snapshot: _Snapshot) -> _Presence:
    raw = _verified_bytes(path, snapshot.size, snapshot.sha256)
    try:
        if raw.decode("cp1252", errors="strict").encode("cp1252", errors="strict") != raw:
            raise ValueError("source codec roundtrip failed")
    except UnicodeError:
        raise ValueError("source CSV strict decoding failed") from None
    presence: dict[str, tuple[bool, ...]] = {}
    event_types: dict[str, str] = {}
    event_counts: Counter[str] = Counter()
    try:
        with io.TextIOWrapper(
            io.BytesIO(raw), encoding="cp1252", errors="strict", newline=""
        ) as stream:
            rows = csv.reader(stream, strict=True)
            if next(rows, None) != list(snapshot.headers):
                raise ValueError("source CSV ordered header mismatch")
            key_index = snapshot.headers.index("CSIRO_ID")
            type_index = snapshot.headers.index("EVENT_TYPE")
            for row in rows:
                if len(row) != len(snapshot.headers):
                    raise ValueError("source CSV row width mismatch")
                key = row[key_index].strip()
                if not key or key in presence:
                    raise ValueError("source CSV blank or duplicate record identifier")
                event_type = row[type_index]
                if event_type not in _EVENT_TYPES:
                    raise ValueError("unexpected source event type")
                event_counts[event_type] += 1
                event_types[key] = event_type
                presence[key] = tuple(bool(value.strip()) for value in row)
                del row
                if len(presence) > snapshot.rows:
                    raise ValueError("source CSV record count mismatch")
    except (csv.Error, UnicodeError):
        raise ValueError("invalid source CSV syntax or decoding") from None
    if len(presence) != snapshot.rows or event_counts != Counter(snapshot.event_counts):
        raise ValueError("source CSV record or type count mismatch")
    return _Presence(presence, event_types)


def _state(values: tuple[bool, ...], index: int | None) -> _State:
    return (
        "absent_column"
        if index is None
        else "present_literal"
        if values[index]
        else "present_blank"
    )


def _segment(
    presence: dict[str, tuple[bool, ...]],
    headers: tuple[str, ...],
    keys: set[str],
    fields: list[str],
) -> _Segment:
    positions = {field: index for index, field in enumerate(headers)}
    result: dict[str, _PresenceCounts] = {}
    for field in fields:
        counts = Counter(_state(presence[key], positions.get(field)) for key in keys)
        result[field] = {
            "absent_column": counts["absent_column"],
            "present_blank": counts["present_blank"],
            "present_literal": counts["present_literal"],
            "literal_fraction_of_source_records": counts["present_literal"] / len(keys)
            if keys
            else None,
        }
    return {"source_records": len(keys), "fields": result}


def _check_conservation(
    segments: dict[str, _Segment],
    transitions: dict[str, dict[_State, dict[_State, int]]],
) -> None:
    original, total, shared, additional = (
        segments[name]
        for name in (
            "original",
            "expanded_total",
            "expanded_shared",
            "expanded_additional",
        )
    )
    if (
        original["source_records"] != shared["source_records"]
        or total["source_records"] != shared["source_records"] + additional["source_records"]
    ):
        raise ValueError("aggregate cohort conservation failed")
    fields = original["fields"].keys()
    if transitions.keys() != fields or any(
        segment["fields"].keys() != fields for segment in segments.values()
    ):
        raise ValueError("aggregate field conservation failed")
    for field in fields:
        for segment in segments.values():
            values = segment["fields"][field]
            counts = (
                values["absent_column"],
                values["present_blank"],
                values["present_literal"],
            )
            size = segment["source_records"]
            if (
                min(counts) < 0
                or sum(counts) != size
                or values["literal_fraction_of_source_records"]
                != (values["present_literal"] / size if size else None)
            ):
                raise ValueError("aggregate state conservation failed")
        matrix = transitions[field]
        if matrix.keys() != set(_STATES) or any(
            row.keys() != set(_STATES) for row in matrix.values()
        ):
            raise ValueError("aggregate transition state inventory failed")
        for state in _STATES:
            if (
                total["fields"][field][state]
                != shared["fields"][field][state] + additional["fields"][field][state]
                or sum(matrix[state].values()) != original["fields"][field][state]
                or sum(matrix[before][state] for before in _STATES)
                != shared["fields"][field][state]
                or any(matrix[state][after] < 0 for after in _STATES)
            ):
                raise ValueError("aggregate marginal conservation failed")


def compare_presence(
    protocol_path: Path,
    original_csv: Path,
    expanded_csv: Path,
    *,
    expected_protocol_sha256: str,
) -> dict[str, object]:
    """Return aggregate literal presence only, with no clinical or identity inference."""
    snapshots, expected_comparison = _load_protocol(protocol_path, expected_protocol_sha256)
    original_spec = snapshots["original_2017_csv"]
    expanded_spec = snapshots["expanded_2018_csv"]
    original_received = _receive_presence(original_csv, original_spec)
    expanded_received = _receive_presence(expanded_csv, expanded_spec)
    original, expanded = original_received.rows, expanded_received.rows
    original_keys, expanded_keys = set(original), set(expanded)
    shared, additional = original_keys & expanded_keys, expanded_keys - original_keys
    comparison = {
        "shared_record_identifiers": len(shared),
        "original_only_record_identifiers": len(original_keys - expanded_keys),
        "expanded_only_record_identifiers": len(additional),
    }
    if comparison != expected_comparison:
        raise ValueError("source CSV identifier containment mismatch")
    if any(
        original_received.event_types[key] != expanded_received.event_types[key] for key in shared
    ):
        raise ValueError("shared source record event type mismatch")
    fields = sorted(set(original_spec.headers) | set(expanded_spec.headers))
    old_positions = {field: index for index, field in enumerate(original_spec.headers)}
    new_positions = {field: index for index, field in enumerate(expanded_spec.headers)}
    transitions: dict[str, dict[_State, dict[_State, int]]] = {}
    for field in fields:
        counts = Counter(
            (
                _state(original[key], old_positions.get(field)),
                _state(expanded[key], new_positions.get(field)),
            )
            for key in shared
        )
        transitions[field] = {
            before: {after: counts[before, after] for after in _STATES} for before in _STATES
        }
    segments = {
        "original": _segment(original, original_spec.headers, original_keys, fields),
        "expanded_total": _segment(expanded, expanded_spec.headers, expanded_keys, fields),
        "expanded_shared": _segment(expanded, expanded_spec.headers, shared, fields),
        "expanded_additional": _segment(expanded, expanded_spec.headers, additional, fields),
    }
    _check_conservation(segments, transitions)
    return {
        "schema": "v01-eatlas-field-presence-receipt-v1",
        "status": "passed",
        "protocol_sha256": expected_protocol_sha256,
        "snapshots": {
            name: {
                "kind": spec.kind,
                "bytes": spec.size,
                "sha256": spec.sha256,
                "encoding": "cp1252",
                "ordered_headers": list(spec.headers),
                "source_records": spec.rows,
                "source_event_type_counts": spec.event_counts,
            }
            for name, spec in snapshots.items()
        },
        "source_version_comparison": comparison,
        "segments": segments,
        "shared_record_presence_transitions": {
            "source_records": len(shared),
            "fields": transitions,
        },
        "interpretation": (
            "Exact-header source-record literal presence only. Exterior whitespace is stripped; "
            "placeholders, zero, negation and unknown tokens are not interpreted. Column absence "
            "differs from a present blank. Presence does not establish measured clinical findings, "
            "usable narrative, first contact, independent people/events or reporting-source membership. "
            "No header aliases, value equivalence, person/event linkage or clinical inference."
        ),
        "raw_values_exported": False,
        "clinical_values_interpreted": False,
        **{flag: False for flag in _FLAGS},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    parser.add_argument("--original-csv", type=Path, required=True)
    parser.add_argument("--expanded-csv", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = compare_presence(
            args.protocol,
            args.original_csv,
            args.expanded_csv,
            expected_protocol_sha256=args.expected_protocol_sha256,
        )
    except ValueError as error:
        parser.exit(1, f"source presence comparison failed: {error}\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
