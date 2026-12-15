"""Prepare and receive private, single-fact V01 annotation packets offline.

Agent review is the default; the explicit human mode preserves legacy packets.
Only declared provenance and mechanical consistency are checked. Isolated agent
passes do not prove independent errors or clinical correctness. Use an approved
private environment for every reviewer and retain the original execution records.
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
AGENT_IDENTITY_FIELDS = {
    "reviewer_id",
    "kind",
    "provider",
    "model",
    "model_revision",
    "runtime",
    "session_id",
    "run_id",
    "prompt_sha256",
    "execution_record_sha256",
    "elapsed_seconds",
    "completed_at",
}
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
MAPPING_V3_SCHEMA = "v01-source-mapping-v3"
MAPPING_V3_FIELDS = MAPPING_FIELDS - {"report_id"} | {"report_associations"}
REPORT_ASSOCIATION_FIELDS = {"report_id", "relationship", "basis", "uncertainty"}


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


def read_pinned_bytes(path: Path, expected: str) -> bytes:
    """Return the exact verified byte buffer, rejecting mutations and linked inputs."""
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


def _schema(name: str, review_kind: str) -> str:
    if review_kind not in ("agent", "human"):
        raise ValueError("unsupported review kind")
    return f"v01-{name}-v{2 if review_kind == 'agent' else 1}"


def _identity(value: object, review_kind: str) -> tuple[str, str]:
    identity = _record(value, AGENT_IDENTITY_FIELDS if review_kind == "agent" else IDENTITY_FIELDS)
    if identity["kind"] != review_kind:
        raise ValueError(f"declared {review_kind} reviewer required")
    if review_kind == "agent":
        for field in ("provider", "model", "runtime", "session_id"):
            _text(identity[field])
        for field in ("model_revision", "run_id"):
            if identity[field] is not None:
                _text(identity[field])
        for field in ("prompt_sha256", "execution_record_sha256"):
            _sha(identity[field])
        if identity["elapsed_seconds"] is not None:
            _seconds(identity["elapsed_seconds"])
    else:
        _text(identity["expertise"])
    _timestamp(identity["completed_at"])
    return (
        _text(identity["reviewer_id"]).strip().casefold(),
        _text(identity["session_id" if review_kind == "agent" else "person_id"]).strip().casefold(),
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


def _unit_seconds(value: object, review_kind: str) -> None:
    if review_kind == "agent" and value is None:
        return
    _seconds(value)


def write_private_outputs(directory: Path, files: dict[str, bytes]) -> None:
    """Create exclusive private outputs outside any Git checkout or linked parent."""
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


def _receipt(
    status: str, counts: dict[str, int], hashes: dict[str, str], review_kind: str
) -> Record:
    receipt: Record = {
        "schema": _schema("annotation-technical-receipt", review_kind),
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
    if review_kind == "agent":
        receipt.update(
            review_kind="agent",
            reference_kind="agent_adjudicated_source_documentation",
            agent_session_isolation_proven=False,
            agent_execution_records_verified=False,
            independent_errors_proven=False,
            human_workload_estimated=False,
            timing_semantics="declared_agent_elapsed_seconds_or_unavailable",
        )
    return receipt


def prepare_packet(
    protocol_path: Path,
    original_csv: Path,
    expanded_csv: Path,
    instructions_path: Path,
    output_dir: Path,
    *,
    expected_protocol_sha256: str,
    expected_instructions_sha256: str,
    review_kind: str = "agent",
    mapping_version: int | None = None,
) -> Record:
    """Create blank private forms; never run an extractor or infer linkage.

    Eligibility is exact EVENT_TYPE == sting and a literalblank SWEATING cell.
    Each nonblank comment field becomes a separate document, without keyword
    selection, text normalization or an invented structured null observation.
    """
    packet_schema = _schema("annotation-packet", review_kind)
    if mapping_version is not None and (type(mapping_version) is not int or mapping_version != 3):
        raise ValueError("unsupported mapping version")
    source = compare_presence(
        protocol_path,
        original_csv,
        expanded_csv,
        expected_protocol_sha256=expected_protocol_sha256,
    )
    snapshot = _record(_record(source["snapshots"])["expanded_2018_csv"])
    source_hash = _sha(snapshot["sha256"])
    raw = read_pinned_bytes(expanded_csv, source_hash)
    if len(raw) != snapshot["bytes"]:
        raise ValueError("source size changed")
    instructions = read_pinned_bytes(instructions_path, expected_instructions_sha256).decode(
        "utf-8"
    )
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
        "schema": packet_schema,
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
    if review_kind == "agent":
        packet["review_kind"] = "agent"
    packet_bytes = _encode(packet)
    packet_hash = _digest(packet_bytes)
    hashes = {
        "source": source_hash,
        "source_protocol": expected_protocol_sha256,
        "instructions": expected_instructions_sha256,
        "packet": packet_hash,
    }
    if not documents:
        write_private_outputs(output_dir, {"private-index.json": packet_bytes})
        return _receipt("no_eligible_documents", {"documents": 0}, hashes, review_kind)
    identity_fields = AGENT_IDENTITY_FIELDS if review_kind == "agent" else IDENTITY_FIELDS
    reviewer: Record = dict.fromkeys(sorted(identity_fields))
    reviewer["kind"] = review_kind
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
        "schema": _schema("first-pass", review_kind),
        "packet_sha256": packet_hash,
        "reviewer": reviewer,
        "instructions": instructions,
        "isolated_first_pass" if review_kind == "agent" else "independent_first_pass": None,
        "documents": [
            {key: d[key] for key in ("document_id", "source_field", "text")} for d in documents
        ],
        "units": labels,
    }
    mapping: Record = {
        "schema": MAPPING_V3_SCHEMA
        if mapping_version == 3
        else _schema("source-mapping", review_kind),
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
    if mapping_version == 3:
        for unit in mapping["units"]:
            del unit["report_id"]
            unit["report_associations"] = []
    adjudication = {
        "schema": _schema("adjudication", review_kind),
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
    write_private_outputs(output_dir, files)
    return _receipt(
        "blank_private_packet_prepared", {"documents": len(documents)}, hashes, review_kind
    )


def _packet(value: Record, review_kind: str) -> dict[str, Record]:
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
        }
        | ({"review_kind"} if review_kind == "agent" else set()),
    )
    if (value["schema"], value["target"], value["snapshot"]) != (
        _schema("annotation-packet", review_kind),
        TARGET,
        "expanded_2018_csv",
    ):
        raise ValueError("unexpected packet scope")
    if review_kind == "agent" and value["review_kind"] != "agent":
        raise ValueError("packet review kind changed")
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


def _labels(
    value: object, documents: dict[str, Record], *, final: bool, review_kind: str
) -> dict[str, Record]:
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
        _unit_seconds(row["seconds"], review_kind)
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


def _report_associations(row: Record) -> list[Record]:
    """Validate supplied citations and possible matches without resolving event identity."""
    raw = row["report_associations"]
    if not isinstance(raw, list):
        raise ValueError("report associations must be an explicit list")
    associations: list[Record] = []
    seen: set[str] = set()
    for item in cast(list[object], raw):
        association = _record(item, REPORT_ASSOCIATION_FIELDS)
        report_id = _text(association["report_id"])
        if report_id in seen:
            raise ValueError("duplicate report association")
        seen.add(report_id)
        _text(association["basis"])
        relationship = association["relationship"]
        if not isinstance(relationship, str) or relationship not in {
            "supplied_citation",
            "possible_report",
        }:
            raise ValueError("unsupported report relationship")
        if not isinstance(association["uncertainty"], str):
            raise ValueError("report association uncertainty must be text")
        if relationship == "possible_report":
            _text(association["uncertainty"])
        associations.append(association)
    if not associations:
        _text(row["uncertainty"])
    return associations


def _check_mapping_components(
    rows: dict[str, Record], identities: dict[str, dict[str, set[str]]]
) -> None:
    """Retain excluded bridges when checking conservative dependence components."""
    parents = {identity: identity for identity in rows}

    def root(identity: str) -> str:
        while parents[identity] != identity:
            parents[identity] = parents[parents[identity]]
            identity = parents[identity]
        return identity

    owners: dict[tuple[str, str], str] = {}
    for identity, known in identities.items():
        for kind, values in known.items():
            for value in values:
                previous = owners.setdefault((kind, value), identity)
                parents[root(identity)] = root(previous)
    component_groups: dict[str, str] = {}
    for identity, row in rows.items():
        if row["status"] == "admitted":
            group = row["group_id"]
            if component_groups.setdefault(root(identity), group) != group:
                raise ValueError("known or possibly related documents cross groups")


def _mapping(
    value: Record, documents: dict[str, Record], packet_hash: str, review_kind: str
) -> dict[str, Record]:
    _record(value, {"schema", "packet_sha256", "reviewer", "locked", "units"})
    v3 = value["schema"] == MAPPING_V3_SCHEMA
    if (
        value["schema"] not in (_schema("source-mapping", review_kind), MAPPING_V3_SCHEMA)
        or value["packet_sha256"] != packet_hash
    ):
        raise ValueError("mapping packet mismatch")
    _identity(value["reviewer"], review_kind)
    if value["locked"] is not True:
        raise ValueError("mapping and partitions must be locked")
    rows = _rows(value["units"], MAPPING_V3_FIELDS if v3 else MAPPING_FIELDS)
    if rows.keys() != documents.keys():
        raise ValueError("incomplete mapping inventory")
    groups: dict[tuple[str, str], str] = {}
    partitions: dict[str, str] = {}
    identities: dict[str, dict[str, set[str]]] = {}
    for identity, row in rows.items():
        _unit_seconds(row["seconds"], review_kind)
        _text(row["reason"])
        if not isinstance(row["uncertainty"], str):
            raise ValueError("mapping uncertainty must be text")
        if not isinstance(row["status"], str) or row["status"] not in {"admitted", "excluded"}:
            raise ValueError("unresolved source grouping")
        associations = _report_associations(row) if v3 else []
        known: dict[str, set[str]] = {"source_key": {_text(documents[identity]["source_key"])}}
        if v3:
            known["report_id"] = {association["report_id"] for association in associations}
            for key in ("event_id", "person_id"):
                if row[key] is not None:
                    known[key] = {_text(row[key])}
            identities[identity] = known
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
        if not v3:
            for key in ("report_id", "event_id", "person_id"):
                if row[key] is not None:
                    known[key] = {_text(row[key])}
        for key, source_identities in known.items():
            for source_identity in source_identities:
                if groups.setdefault((key, source_identity), group) != group:
                    raise ValueError("known related documents cross groups")
        if row["group_basis"] == "reviewed_event" and row["event_id"] is None:
            raise ValueError("reviewed event basis lacks event evidence")
        has_report = (
            any(item["relationship"] == "supplied_citation" for item in associations)
            if v3
            else row["report_id"] is not None
        )
        if row["group_basis"] == "reviewed_report" and not has_report:
            raise ValueError("reviewed report basis lacks report evidence")
        if v3 and any(item["relationship"] == "possible_report" for item in associations):
            if row["group_basis"] != "conservative_possible_overlap":
                raise ValueError("possible report membership requires conservative grouping")
    if v3:
        _check_mapping_components(rows, identities)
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
    review_kind: str = "agent",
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
    raw = {key: read_pinned_bytes(path, expected_hashes[key]) for key, path in paths.items()}
    packet = _decode(raw["packet"])
    documents = _packet(packet, review_kind)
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
                "isolated_first_pass" if review_kind == "agent" else "independent_first_pass",
            },
        )
        if (
            value["schema"] != _schema("first-pass", review_kind)
            or value["packet_sha256"] != packet_hash
        ):
            raise ValueError("first-pass packet mismatch")
        if value["instructions"] != packet["instructions"]:
            raise ValueError("first-pass instructions changed")
        declaration = "isolated_first_pass" if review_kind == "agent" else "independent_first_pass"
        if value[declaration] is not True:
            raise ValueError("isolated or independent first-pass declaration required")
        presented = _rows(value["documents"], {"document_id", "source_field", "text"})
        if presented != {
            name: {k: row[k] for k in ("document_id", "source_field", "text")}
            for name, row in documents.items()
        }:
            raise ValueError("first-pass documents changed")
        reviewer_ids.append(_identity(value["reviewer"], review_kind))
        completed.append(_timestamp(_record(value["reviewer"])["completed_at"]))
        _labels(value["units"], documents, final=False, review_kind=review_kind)
    if any(reviewer_ids[0][i] == reviewer_ids[1][i] for i in (0, 1)):
        raise ValueError("first passes require distinct declared reviewers and identities")
    mapping_value = _decode(raw["mapping"])
    mapping = _mapping(mapping_value, documents, packet_hash, review_kind)
    mapping_reviewer = _identity(mapping_value["reviewer"], review_kind)
    completed.append(_timestamp(_record(mapping_value["reviewer"])["completed_at"]))
    adjudication = _decode(raw["adjudication"])
    _record(
        adjudication,
        {"schema", "packet_sha256", "reviewer", "first_pass_sha256", "mapping_sha256", "units"},
    )
    if (
        adjudication["schema"] != _schema("adjudication", review_kind)
        or adjudication["packet_sha256"] != packet_hash
        or adjudication["mapping_sha256"] != expected_hashes["mapping"]
        or adjudication["first_pass_sha256"]
        != [expected_hashes["first_pass_a"], expected_hashes["first_pass_b"]]
    ):
        raise ValueError("adjudication input identity mismatch")
    adjudicator = _identity(adjudication["reviewer"], review_kind)
    adjudication_session_reused = review_kind == "agent" and any(
        adjudicator[1] == reviewer[1] for reviewer in (*reviewer_ids, mapping_reviewer)
    )
    if _timestamp(_record(adjudication["reviewer"])["completed_at"]) < max(completed):
        raise ValueError("adjudication predates its input reviews")
    labels = _labels(adjudication["units"], documents, final=True, review_kind=review_kind)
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
    private_reference: Record = {
        "schema": (
            "v01-agent-adjudicated-reference-v1"
            if review_kind == "agent"
            else "v01-mechanical-reference-v1"
        ),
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
    if review_kind == "agent":
        private_reference.update(
            reference_kind="agent_adjudicated_source_documentation",
            comparison_interpretation="agreement_with_agent_reference",
            reviewer_provenance={
                key: _decode(raw[key])["reviewer"] for key in paths if key != "packet"
            },
            agent_session_isolation_proven=False,
            agent_execution_records_verified=False,
            independent_errors_proven=False,
            adjudication_session_reused=adjudication_session_reused,
            clinical_accuracy_validated=False,
            human_workload_estimated=False,
            timing_semantics="declared_agent_elapsed_seconds_or_unavailable",
        )
    reference_raw = _encode(private_reference)
    files = {
        "private-index.json": raw["packet"],
        "first-pass-a.json": raw["first_pass_a"],
        "first-pass-b.json": raw["first_pass_b"],
        "mapping.json": raw["mapping"],
        "adjudication.json": raw["adjudication"],
        "agent-reference.json" if review_kind == "agent" else "reference.json": reference_raw,
    }
    write_private_outputs(output_dir, files)
    counts = Counter(document.partition for document in admitted.values())
    return _receipt(
        (
            "private_agent_reference_mechanically_validated"
            if review_kind == "agent"
            else "private_reference_mechanically_validated"
        ),
        {
            "packet_documents": len(documents),
            "admitted_documents": len(admitted),
            "excluded_documents": len(documents) - len(admitted),
            "development_documents": counts["development"],
            "evaluation_documents": counts["evaluation"],
            "declared_first_pass_reviewers": 2,
        },
        {**expected_hashes, "private_reference": _digest(reference_raw)},
        review_kind,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="clinical_annotation_intake", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    for name in ("protocol", "original-csv", "expanded-csv", "instructions", "output-dir"):
        prepare.add_argument("--" + name, type=Path, required=True)
    for name in ("protocol-sha256", "instructions-sha256"):
        prepare.add_argument("--" + name, required=True)
    prepare.add_argument(
        "--mapping-version",
        type=int,
        choices=(3,),
        help="Opt in to multiple report associations; default preserves the legacy review-kind schema.",
    )
    receive = commands.add_parser("receive")
    for name in ("packet", "first-pass-a", "first-pass-b", "mapping", "adjudication"):
        receive.add_argument("--" + name, type=Path, required=True)
        receive.add_argument("--" + name + "-sha256", required=True)
    receive.add_argument("--output-dir", type=Path, required=True)
    for command in (prepare, receive):
        command.add_argument("--review-kind", choices=("agent", "human"), default="agent")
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
                review_kind=args.review_kind,
                mapping_version=args.mapping_version,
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
                review_kind=args.review_kind,
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, csv.Error, UnicodeError):
        print(
            json.dumps(
                {
                    "schema": _schema("annotation-technical-receipt", args.review_kind),
                    "status": "failed",
                    "reason": "private_input_or_output_validation_failed",
                },
                sort_keys=True,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
