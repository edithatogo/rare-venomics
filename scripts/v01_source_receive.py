"""Receive two pinned local eAtlas CSV snapshots; no clinical interpretation.

The caller supplies an independently reviewed contract SHA-256 and stable local
files. No source is fetched, rewritten, published or admitted for analysis.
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
from typing import cast

from model_eval import verify_artifact

_SNAPSHOTS = {
    "expanded_2018_csv": ("expanded_original_csv", "cp1252"),
    "historical_2017_service_csv": ("historical_service_projection_csv", "utf-8"),
}
_COMPARISON_KEYS = {
    "shared_record_identifiers",
    "historical_only_record_identifiers",
    "expanded_only_record_identifiers",
}
_INTERPRETATION = (
    "Source record identities and structural counts only; source rows are not "
    "independently established people, events or specimens. No clinical interpretation, "
    "narrative equivalence, original-workbook identity or scientific admission follows."
)


@dataclass(frozen=True)
class _Snapshot:
    kind: str
    size: int
    sha256: str
    encoding: str
    headers: tuple[str, ...]
    rows: int
    event_counts: dict[str, int]


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError("invalid source contract object")
    return cast(dict[str, object], value)


def _integer(value: object, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError("invalid source contract count")
    return value


def _sha256(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("invalid SHA-256 pin")
    return value


def _counts(value: object, keys: set[str]) -> dict[str, int]:
    fields = _object(value)
    if fields.keys() != keys:
        raise ValueError("unexpected source contract count fields")
    return {key: _integer(count) for key, count in fields.items()}


def _verified_bytes(path: Path, size: int, digest: str) -> bytes:
    try:
        verify_artifact(path, size, digest)
        raw = path.read_bytes()
    except (OSError, ValueError):
        raise ValueError("local artifact identity check failed") from None
    # Bind parsing to this buffer, even if a writer replaced the file after verification.
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("local artifact changed after verification")
    return raw


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate source contract field")
        result[key] = value
    return result


def _load_contract(
    path: Path, expected_sha256: str
) -> tuple[dict[str, _Snapshot], dict[str, int], str]:
    digest = _sha256(expected_sha256)
    try:
        size = path.stat().st_size
    except OSError:
        raise ValueError("source contract unavailable") from None
    raw = _verified_bytes(path, size, digest)
    try:
        decoded: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (UnicodeError, ValueError):
        raise ValueError("invalid source contract JSON") from None
    contract = _object(decoded)
    if contract.get("schema") != "v01-eatlas-source-snapshots-v1":
        raise ValueError("unexpected source contract schema")
    if (
        contract.get("source_key")
        != {
            "field": "CSIRO_ID",
            "normalization": "strip_exterior_whitespace",
        }
        or contract.get("event_type_comparison") != "exact_literal"
    ):
        raise ValueError("unexpected source comparison policy")
    for flag in (
        "scientific_admission",
        "clinical_effects_fitted",
        "n1_frozen",
        "public_row_redistribution",
    ):
        if contract.get(flag) is not False:
            raise ValueError("source contract exceeds structural receiving scope")
    receipt = _object(contract.get("source_receipt"))
    _integer(receipt.get("bytes"), minimum=1)
    receipt_digest = _sha256(receipt.get("sha256"))
    snapshots = _object(contract.get("snapshots"))
    if snapshots.keys() != _SNAPSHOTS.keys():
        raise ValueError("unexpected source snapshot inventory")
    parsed: dict[str, _Snapshot] = {}
    for name, (kind, encoding) in _SNAPSHOTS.items():
        fields = _object(snapshots[name])
        if fields.get("kind") != kind or fields.get("encoding") != encoding:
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
        counts = _counts(fields.get("source_event_type_counts"), {"sting", "specimen", "salp"})
        if sum(counts.values()) != rows:
            raise ValueError("inconsistent source record counts")
        parsed[name] = _Snapshot(
            kind,
            _integer(fields.get("bytes"), minimum=1),
            _sha256(fields.get("sha256")),
            encoding,
            names,
            rows,
            counts,
        )
    comparison = _counts(contract.get("source_version_comparison"), _COMPARISON_KEYS)
    historical_rows = parsed["historical_2017_service_csv"].rows
    if comparison != {
        "shared_record_identifiers": historical_rows,
        "historical_only_record_identifiers": 0,
        "expanded_only_record_identifiers": parsed["expanded_2018_csv"].rows - historical_rows,
    }:
        raise ValueError("inconsistent source containment contract")
    return parsed, comparison, receipt_digest


def _receive_snapshot(path: Path, snapshot: _Snapshot) -> tuple[dict[str, object], set[str]]:
    raw = _verified_bytes(path, snapshot.size, snapshot.sha256)
    try:
        text = raw.decode(snapshot.encoding, errors="strict")
        if text.encode(snapshot.encoding, errors="strict") != raw:
            raise ValueError("source codec roundtrip failed")
    except UnicodeError:
        raise ValueError("source CSV strict decoding failed") from None
    identifiers: set[str] = set()
    event_counts: Counter[str] = Counter()
    count = 0
    try:
        rows = csv.reader(io.StringIO(text, newline=""), strict=True)
        if next(rows, None) != list(snapshot.headers):
            raise ValueError("source CSV ordered header mismatch")
        key_index = snapshot.headers.index("CSIRO_ID")
        type_index = snapshot.headers.index("EVENT_TYPE")
        for row in rows:
            if len(row) != len(snapshot.headers):
                raise ValueError("source CSV row width mismatch")
            key = row[key_index].strip()
            if not key or key in identifiers:
                raise ValueError("source CSV blank or duplicate record identifier")
            identifiers.add(key)
            event_counts[row[type_index]] += 1
            count += 1
            if count > snapshot.rows:
                raise ValueError("source CSV record count mismatch")
    except csv.Error:
        raise ValueError("invalid source CSV syntax") from None
    if count != snapshot.rows or event_counts != Counter(snapshot.event_counts):
        raise ValueError("source CSV record or type count mismatch")
    return {
        "kind": snapshot.kind,
        "bytes": len(raw),
        "sha256": snapshot.sha256,
        "encoding": snapshot.encoding,
        "ordered_headers": list(snapshot.headers),
        "row_count": count,
        "unique_source_identifiers": len(identifiers),
        "source_event_type_counts": dict(snapshot.event_counts),
    }, identifiers


def receive_snapshots(
    contract_path: Path,
    expanded_csv: Path,
    historical_csv: Path,
    *,
    expected_contract_sha256: str,
) -> dict[str, object]:
    """Verify a separately pinned contract and report only structural metadata.

    The expected digest must come from independent contract review, not from
    hashing whichever contract was supplied to this call. Source identifiers
    remain private and are discarded after the exact containment check.
    """
    snapshots, expected_comparison, receipt_digest = _load_contract(
        contract_path, expected_contract_sha256
    )
    expanded, expanded_keys = _receive_snapshot(expanded_csv, snapshots["expanded_2018_csv"])
    historical, historical_keys = _receive_snapshot(
        historical_csv, snapshots["historical_2017_service_csv"]
    )
    comparison = {
        "shared_record_identifiers": len(historical_keys & expanded_keys),
        "historical_only_record_identifiers": len(historical_keys - expanded_keys),
        "expanded_only_record_identifiers": len(expanded_keys - historical_keys),
    }
    if comparison != expected_comparison:
        raise ValueError("source CSV identifier containment mismatch")
    return {
        "schema": "v01-eatlas-source-receiving-v1",
        "status": "passed",
        "contract_sha256": expected_contract_sha256,
        "source_receipt_sha256": receipt_digest,
        "snapshots": {"expanded_2018_csv": expanded, "historical_2017_service_csv": historical},
        "source_version_comparison": comparison,
        "interpretation": _INTERPRETATION,
        "scientific_admission": False,
        "clinical_effects_fitted": False,
        "n1_frozen": False,
        "public_row_redistribution": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--expected-contract-sha256", required=True)
    parser.add_argument("--expanded-csv", type=Path, required=True)
    parser.add_argument("--historical-csv", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = receive_snapshots(
            args.contract,
            args.expanded_csv,
            args.historical_csv,
            expected_contract_sha256=args.expected_contract_sha256,
        )
    except ValueError as error:
        parser.exit(1, f"source receiving failed: {error}\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
