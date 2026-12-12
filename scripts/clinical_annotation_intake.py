"""Prepare and receive private, single-fact V01 annotation packets offline.

Only declared provenance and mechanical consistency are checked. Human identity,
independence, expertise, clinical correctness, scientific admission and public
disclosure require their separate evidence. Use an approved private environment.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import secrets
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from clinical_extraction_eval import Document, Evidence, Facts, benchmark_digest
from clinical_extraction_run import decode_response
from model_eval import verify_artifact
from v01_source_presence import compare_presence

Record = dict[str, Any]
ROOT = Path(__file__).resolve().parents[1]
FIELDS = {"EVENT_COMMENTS", "PATIENT_COMMENTS"}
TARGET = "sweating"
MAX_JSON_BYTES = 32 * 1024 * 1024
IDENTITY_FIELDS = {"reviewer_id", "person_id", "kind", "expertise", "completed_at"}
LABEL_FIELDS = {"document_id", "status", "evidence", "reason", "seconds"}
MAPPING_FIELDS = {
    "document_id",
    "status",
    "report_id",
    "event_id",
    "person_id",
    "group_id",
    "group_basis",
    "partition",
    "reason",
    "uncertainty",
    "seconds",
}


def _record(value: object, keys: set[str] | None = None) -> Record:
    if not isinstance(value, dict) or (keys is not None and value.keys() != keys):
        raise ValueError("unexpected object fields")
    return cast(Record, value)


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("nonblank text required")
    return value


def _sha(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ValueError("invalid SHA-256")
    return value


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def _unique(pairs: list[tuple[str, object]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _bytes(path: Path, expected: str) -> bytes:
    _sha(expected)
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("regular private input required")
    size = path.stat().st_size
    if not 0 < size <= MAX_JSON_BYTES:
        raise ValueError("private input size out of bounds")
    verify_artifact(path, size, expected)
    raw = path.read_bytes()
    if len(raw) != size or _digest(raw) != expected:
        raise ValueError("private input changed after verification")
    return raw


def _decode(raw: bytes) -> Record:
    return _record(json.loads(raw.decode("utf-8"), object_pairs_hook=_unique))


def _rows(value: object, keys: set[str]) -> dict[str, Record]:
    if not isinstance(value, list) or not value:
        raise ValueError("nonempty unit inventory required")
    result: dict[str, Record] = {}
    for item in cast(list[object], value):
        row = _record(item, keys)
        identity = _text(row["document_id"])
        if identity in result:
            raise ValueError("duplicate unit")
        result[identity] = row
    return result


def _identity(value: object) -> tuple[str, str]:
    identity = _record(value, IDENTITY_FIELDS)
    if identity["kind"] != "human":
        raise ValueError("declared human reviewer required")
    _text(identity["expertise"])
    _timestamp(identity["completed_at"])
    return (
        _text(identity["reviewer_id"]).strip().casefold(),
        _text(identity["person_id"]).strip().casefold(),
    )


def _timestamp(value: object) -> datetime:
    try:
        timestamp = datetime.fromisoformat(_text(value).replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid completed timestamp") from None
    if timestamp.utcoffset() is None or timestamp > datetime.now(UTC):
        raise ValueError("completed timestamp must be timezone-aware and not in the future")
    return timestamp


def _seconds(value: object) -> float:
    if type(value) not in (int, float):
        raise ValueError("observed elapsed seconds required")
    try:
        number = float(cast(int | float, value))
    except OverflowError:
        raise ValueError("invalid elapsed seconds") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError("observed elapsed seconds required")
    return float(number)


def _write_private(directory: Path, files: dict[str, bytes]) -> None:
    if (
        directory.absolute() != directory.resolve()
        or directory.resolve().is_relative_to(ROOT)
        or any((parent / ".git").exists() for parent in (directory, *directory.parents))
    ):
        raise ValueError("private output must be outside the repository without linked parents")
    directory.mkdir(mode=0o700)
    for name, data in files.items():
        descriptor = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)


def _receipt(status: str, counts: dict[str, int], hashes: dict[str, str]) -> Record:
    return {
        "schema": "v01-annotation-technical-receipt-v1",
        "status": status,
        "counts": counts,
        "whole_file_sha256": hashes,
        "human_independence_proven": False,
        "reviewer_qualification_proven": False,
        "clinical_correctness_proven": False,
        "clinical_admission": False,
        "clinical_performance_estimated": False,
        "public_release_approved": False,
    }


def prepare_packet(
    protocol_path: Path,
    original_csv: Path,
    expanded_csv: Path,
    instructions_path: Path,
    output_dir: Path,
    *,
    expected_protocol_sha256: str,
    expected_instructions_sha256: str,
) -> Record:
    """Create blank private forms; never run an extractor or infer linkage.

    Eligibility is exact EVENT_TYPE == sting and a literalblank SWEATING cell.
    Each nonblank comment field becomes a separate document, without keyword
    selection, text normalization or an invented structured null observation.
    """
    source = compare_presence(
        protocol_path,
        original_csv,
        expanded_csv,
        expected_protocol_sha256=expected_protocol_sha256,
    )
    snapshot = _record(_record(source["snapshots"])["expanded_2018_csv"])
    source_hash = _sha(snapshot["sha256"])
    raw = _bytes(expanded_csv, source_hash)
    if len(raw) != snapshot["bytes"]:
        raise ValueError("source size changed")
    instructions = _bytes(instructions_path, expected_instructions_sha256).decode("utf-8")
    _text(instructions)
    documents: list[Record] = []
    eligible_records = 0
    records_with_comments = 0
    by_field: Counter[str] = Counter()
    with io.TextIOWrapper(
        io.BytesIO(raw), encoding="cp1252", errors="strict", newline=""
    ) as stream:
        rows = csv.DictReader(stream, strict=True)
        if not {"CSIRO_ID", "EVENT_TYPE", "SWEATING", *FIELDS} <= set(rows.fieldnames or []):
            raise ValueError("required source fields absent")
        for row in rows:
            if row["EVENT_TYPE"] != "sting" or row["SWEATING"].strip():
                continue
            eligible_records += 1
            before = len(documents)
            for field in sorted(FIELDS):
                text = row[field]
                if text.strip():
                    documents.append(
                        {
                            "document_id": "d_" + secrets.token_hex(16),
                            "source_key": row["CSIRO_ID"].strip(),
                            "source_field": field,
                            "text": text,
                        }
                    )
                    by_field[field] += 1
            records_with_comments += int(len(documents) > before)
    packet: Record = {
        "schema": "v01-annotation-packet-v1",
        "target": TARGET,
        "snapshot": "expanded_2018_csv",
        "source_sha256": source_hash,
        "source_protocol_sha256": expected_protocol_sha256,
        "instructions_sha256": expected_instructions_sha256,
        "instructions": instructions,
        "source_coverage": {
            "source_records": snapshot["source_records"],
            "source_sting_records": _record(snapshot["source_event_type_counts"])["sting"],
            "eligible_sting_records": eligible_records,
            "records_with_comments": records_with_comments,
            "records_without_comments": eligible_records - records_with_comments,
            "selected_documents": len(documents),
            "documents_by_source_field": {field: by_field[field] for field in sorted(FIELDS)},
        },
        "documents": documents,
    }
    packet_bytes = _encode(packet)
    packet_hash = _digest(packet_bytes)
    hashes = {
        "source": source_hash,
        "source_protocol": expected_protocol_sha256,
        "instructions": expected_instructions_sha256,
        "packet": packet_hash,
    }
    if not documents:
        _write_private(output_dir, {"private-index.json": packet_bytes})
        return _receipt("no_eligible_documents", {"documents": 0}, hashes)
    reviewer = {
        "reviewer_id": None,
        "person_id": None,
        "kind": "human",
        "expertise": None,
        "completed_at": None,
    }
    labels = [
        {
            "document_id": d["document_id"],
            "status": "pending",
            "evidence": None,
            "reason": "",
            "seconds": None,
        }
        for d in documents
    ]
    first_pass = {
        "schema": "v01-first-pass-v1",
        "packet_sha256": packet_hash,
        "reviewer": reviewer,
        "instructions": instructions,
        "independent_first_pass": None,
        "documents": [
            {key: d[key] for key in ("document_id", "source_field", "text")} for d in documents
        ],
        "units": labels,
    }
    mapping = {
        "schema": "v01-source-mapping-v1",
        "packet_sha256": packet_hash,
        "reviewer": reviewer,
        "locked": False,
        "units": [
            {
                "document_id": d["document_id"],
                "status": "pending",
                "report_id": None,
                "event_id": None,
                "person_id": None,
                "group_id": None,
                "group_basis": None,
                "partition": None,
                "reason": "",
                "uncertainty": "",
                "seconds": None,
            }
            for d in documents
        ],
    }
    adjudication = {
        "schema": "v01-adjudication-v1",
        "packet_sha256": packet_hash,
        "reviewer": reviewer,
        "first_pass_sha256": [None, None],
        "mapping_sha256": None,
        "units": labels,
    }
    files = {
        "private-index.json": packet_bytes,
        "reviewer-a.json": _encode(first_pass),
        "reviewer-b.json": _encode(first_pass),
        "mapping.json": _encode(mapping),
        "adjudication.json": _encode(adjudication),
    }
    _write_private(output_dir, files)
    return _receipt("blank_private_packet_prepared", {"documents": len(documents)}, hashes)


def _packet(value: Record) -> dict[str, Record]:
    _record(
        value,
        {
            "schema",
            "target",
            "snapshot",
            "source_sha256",
            "source_protocol_sha256",
            "instructions_sha256",
            "instructions",
            "source_coverage",
            "documents",
        },
    )
    if (value["schema"], value["target"], value["snapshot"]) != (
        "v01-annotation-packet-v1",
        TARGET,
        "expanded_2018_csv",
    ):
        raise ValueError("unexpected packet scope")
    for key in ("source_sha256", "source_protocol_sha256", "instructions_sha256"):
        _sha(value[key])
    if _digest(_text(value["instructions"]).encode()) != value["instructions_sha256"]:
        raise ValueError("instruction digest mismatch")
    documents = _rows(value["documents"], {"document_id", "source_key", "source_field", "text"})
    source_units: set[tuple[str, str]] = set()
    for identity, row in documents.items():
        if (
            re.fullmatch(r"d_[a-f0-9]{32}", identity) is None
            or not isinstance(row["source_field"], str)
            or row["source_field"] not in FIELDS
        ):
            raise ValueError("invalid opaque document or source field")
        unit = (_text(row["source_key"]), row["source_field"])
        if unit in source_units:
            raise ValueError("duplicate source document")
        source_units.add(unit)
        _text(row["text"])
    coverage = _record(
        value["source_coverage"],
        {
            "source_records",
            "source_sting_records",
            "eligible_sting_records",
            "records_with_comments",
            "records_without_comments",
            "selected_documents",
            "documents_by_source_field",
        },
    )
    for key in coverage.keys() - {"documents_by_source_field"}:
        if type(coverage[key]) is not int or coverage[key] < 0:
            raise ValueError("invalid source denominator")
    fields = _record(coverage["documents_by_source_field"], FIELDS)
    observed = Counter(row["source_field"] for row in documents.values())
    if (
        any(type(fields[field]) is not int or fields[field] != observed[field] for field in FIELDS)
        or coverage["selected_documents"] != len(documents)
        or coverage["records_with_comments"]
        != len({row["source_key"] for row in documents.values()})
        or coverage["eligible_sting_records"]
        != coverage["records_with_comments"] + coverage["records_without_comments"]
        or not coverage["source_records"]
        >= coverage["source_sting_records"]
        >= coverage["eligible_sting_records"]
    ):
        raise ValueError("source denominator conservation failed")
    return documents


def _labels(value: object, documents: dict[str, Record], *, final: bool) -> dict[str, Record]:
    rows = _rows(value, LABEL_FIELDS)
    if rows.keys() != documents.keys():
        raise ValueError("incomplete label inventory")
    for identity, row in rows.items():
        status = row["status"]
        if not isinstance(status, str) or status not in {
            "no_nominated_fact",
            "ambiguous",
            "evidence",
            "excluded",
        }:
            raise ValueError("unfinished or invalid label")
        if final and status == "ambiguous":
            raise ValueError("unresolved adjudication")
        _seconds(row["seconds"])
        if not isinstance(row["reason"], str):
            raise ValueError("label reason must be text")
        if final or status in {"ambiguous", "excluded"}:
            _text(row["reason"])
        evidence: Evidence | None = decode_response(json.dumps(row["evidence"], allow_nan=False))
        if (status == "evidence") != (evidence is not None):
            raise ValueError("label status and evidence disagree")
        if evidence is not None:
            benchmark_digest(
                {identity: Document("span-check", "evaluation", documents[identity]["text"])},
                {(identity, TARGET): evidence},
            )
    return rows


def _mapping(value: Record, documents: dict[str, Record], packet_hash: str) -> dict[str, Record]:
    _record(value, {"schema", "packet_sha256", "reviewer", "locked", "units"})
    if value["schema"] != "v01-source-mapping-v1" or value["packet_sha256"] != packet_hash:
        raise ValueError("mapping packet mismatch")
    _identity(value["reviewer"])
    if value["locked"] is not True:
        raise ValueError("mapping and partitions must be locked")
    rows = _rows(value["units"], MAPPING_FIELDS)
    if rows.keys() != documents.keys():
        raise ValueError("incomplete mapping inventory")
    groups: dict[tuple[str, str], str] = {}
    partitions: dict[str, str] = {}
    for identity, row in rows.items():
        _seconds(row["seconds"])
        _text(row["reason"])
        if not isinstance(row["uncertainty"], str):
            raise ValueError("mapping uncertainty must be text")
        if not isinstance(row["status"], str) or row["status"] not in {"admitted", "excluded"}:
            raise ValueError("unresolved source grouping")
        if row["status"] == "excluded":
            continue
        group = _text(row["group_id"])
        partition = row["partition"]
        if not isinstance(partition, str) or partition not in {"development", "evaluation"}:
            raise ValueError("invalid locked partition")
        if not isinstance(row["group_basis"], str) or row["group_basis"] not in {
            "reviewed_event",
            "reviewed_report",
            "conservative_possible_overlap",
        }:
            raise ValueError("unsupported grouping basis")
        if row["group_basis"] == "conservative_possible_overlap":
            _text(row["uncertainty"])
        if partitions.setdefault(group, partition) != partition:
            raise ValueError("group crosses partitions")
        known = {"source_key": documents[identity]["source_key"]}
        for key in ("report_id", "event_id", "person_id"):
            if row[key] is not None:
                known[key] = _text(row[key])
        for key, source_identity in known.items():
            if groups.setdefault((key, source_identity), group) != group:
                raise ValueError("known related documents cross groups")
        if row["group_basis"] == "reviewed_event" and row["event_id"] is None:
            raise ValueError("reviewed event basis lacks event evidence")
        if row["group_basis"] == "reviewed_report" and row["report_id"] is None:
            raise ValueError("reviewed report basis lacks report evidence")
    return rows


def receive_reference(
    packet_path: Path,
    first_pass_a: Path,
    first_pass_b: Path,
    mapping_path: Path,
    adjudication_path: Path,
    output_dir: Path,
    *,
    expected_hashes: dict[str, str],
) -> Record:
    """Preserve submitted originals and export only a mechanically valid private reference."""
    paths = {
        "packet": packet_path,
        "first_pass_a": first_pass_a,
        "first_pass_b": first_pass_b,
        "mapping": mapping_path,
        "adjudication": adjudication_path,
    }
    if expected_hashes.keys() != paths.keys():
        raise ValueError("complete independent input pins required")
    raw = {key: _bytes(path, expected_hashes[key]) for key, path in paths.items()}
    packet = _decode(raw["packet"])
    documents = _packet(packet)
    packet_hash = expected_hashes["packet"]
    reviewer_ids: list[tuple[str, str]] = []
    completed: list[datetime] = []
    for key in ("first_pass_a", "first_pass_b"):
        value = _decode(raw[key])
        _record(
            value,
            {
                "schema",
                "packet_sha256",
                "reviewer",
                "instructions",
                "documents",
                "units",
                "independent_first_pass",
            },
        )
        if value["schema"] != "v01-first-pass-v1" or value["packet_sha256"] != packet_hash:
            raise ValueError("first-pass packet mismatch")
        if value["instructions"] != packet["instructions"]:
            raise ValueError("first-pass instructions changed")
        if value["independent_first_pass"] is not True:
            raise ValueError("independent first-pass declaration required")
        presented = _rows(value["documents"], {"document_id", "source_field", "text"})
        if presented != {
            name: {k: row[k] for k in ("document_id", "source_field", "text")}
            for name, row in documents.items()
        }:
            raise ValueError("first-pass documents changed")
        reviewer_ids.append(_identity(value["reviewer"]))
        completed.append(_timestamp(_record(value["reviewer"])["completed_at"]))
        _labels(value["units"], documents, final=False)
    if any(reviewer_ids[0][i] == reviewer_ids[1][i] for i in (0, 1)):
        raise ValueError("first passes require distinct declared reviewers and people")
    mapping_value = _decode(raw["mapping"])
    mapping = _mapping(mapping_value, documents, packet_hash)
    completed.append(_timestamp(_record(mapping_value["reviewer"])["completed_at"]))
    adjudication = _decode(raw["adjudication"])
    _record(
        adjudication,
        {"schema", "packet_sha256", "reviewer", "first_pass_sha256", "mapping_sha256", "units"},
    )
    if (
        adjudication["schema"] != "v01-adjudication-v1"
        or adjudication["packet_sha256"] != packet_hash
        or adjudication["mapping_sha256"] != expected_hashes["mapping"]
        or adjudication["first_pass_sha256"]
        != [expected_hashes["first_pass_a"], expected_hashes["first_pass_b"]]
    ):
        raise ValueError("adjudication input identity mismatch")
    _identity(adjudication["reviewer"])
    if _timestamp(_record(adjudication["reviewer"])["completed_at"]) < max(completed):
        raise ValueError("adjudication predates its input reviews")
    labels = _labels(adjudication["units"], documents, final=True)
    admitted: dict[str, Document] = {}
    reference: Facts = {}
    development: list[Record] = []
    for name, row in labels.items():
        if (mapping[name]["status"] == "excluded") != (row["status"] == "excluded"):
            raise ValueError("mapping and adjudication exclusion disagree")
        if row["status"] == "excluded":
            continue
        admitted[name] = Document(
            mapping[name]["group_id"], mapping[name]["partition"], documents[name]["text"]
        )
        evidence = decode_response(json.dumps(row["evidence"], allow_nan=False))
        if admitted[name].partition == "evaluation":
            reference[(name, TARGET)] = evidence
        else:
            development.append(row)
    benchmark = benchmark_digest(admitted, reference)
    private_reference = {
        "schema": "v01-mechanical-reference-v1",
        "target": TARGET,
        "benchmark_sha256": benchmark,
        "documents": {key: asdict(value) for key, value in admitted.items()},
        "reference": [
            {
                "document_id": name,
                "field": field,
                "evidence": None if fact is None else asdict(fact),
            }
            for (name, field), fact in sorted(reference.items())
        ],
        "development_labels": development,
        "excluded_document_ids": [
            key for key, row in labels.items() if row["status"] == "excluded"
        ],
        "structured_observations": [],
        "source_coverage": packet["source_coverage"],
        "input_sha256": expected_hashes,
        "clinical_admission": False,
    }
    reference_raw = _encode(private_reference)
    files = {
        "private-index.json": raw["packet"],
        "first-pass-a.json": raw["first_pass_a"],
        "first-pass-b.json": raw["first_pass_b"],
        "mapping.json": raw["mapping"],
        "adjudication.json": raw["adjudication"],
        "reference.json": reference_raw,
    }
    _write_private(output_dir, files)
    counts = Counter(document.partition for document in admitted.values())
    return _receipt(
        "private_reference_mechanically_validated",
        {
            "packet_documents": len(documents),
            "admitted_documents": len(admitted),
            "excluded_documents": len(documents) - len(admitted),
            "development_documents": counts["development"],
            "evaluation_documents": counts["evaluation"],
            "declared_first_pass_reviewers": 2,
        },
        {**expected_hashes, "private_reference": _digest(reference_raw)},
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clinical_annotation_intake", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    for name in ("protocol", "original-csv", "expanded-csv", "instructions", "output-dir"):
        prepare.add_argument("--" + name, type=Path, required=True)
    for name in ("protocol-sha256", "instructions-sha256"):
        prepare.add_argument("--" + name, required=True)
    receive = commands.add_parser("receive")
    for name in ("packet", "first-pass-a", "first-pass-b", "mapping", "adjudication"):
        receive.add_argument("--" + name, type=Path, required=True)
        receive.add_argument("--" + name + "-sha256", required=True)
    receive.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare_packet(
                args.protocol,
                args.original_csv,
                args.expanded_csv,
                args.instructions,
                args.output_dir,
                expected_protocol_sha256=args.protocol_sha256,
                expected_instructions_sha256=args.instructions_sha256,
            )
        else:
            result = receive_reference(
                args.packet,
                args.first_pass_a,
                args.first_pass_b,
                args.mapping,
                args.adjudication,
                args.output_dir,
                expected_hashes={
                    key: getattr(args, key + "_sha256")
                    for key in ("packet", "first_pass_a", "first_pass_b", "mapping", "adjudication")
                },
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, csv.Error, UnicodeError):
        print(
            json.dumps(
                {
                    "schema": "v01-annotation-technical-receipt-v1",
                    "status": "failed",
                    "reason": "private_input_or_output_validation_failed",
                },
                sort_keys=True,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
