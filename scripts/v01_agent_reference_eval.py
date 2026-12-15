"""Evaluate frozen deterministic baselines against a private V01 agent reference.

Binds the complete private agent-reference.json whole-file SHA-256, schema,
reference origin, preserved first-pass/mapping/adjudication originals, benchmark
digest and frozen literal rules. Emits aggregate-only metrics, inter-agent
agreement and agent execution resource summaries without clinical validation,
human-workload claims or automatic public release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, NoReturn, cast

# Reuse the canonical versioned validators. Historical N1 executions retain
# their pinned source; accepting v3 requires newly bound mapping/adjudication bytes.
from clinical_annotation_intake import (
    MAPPING_V3_SCHEMA,
    _mapping,  # pyright: ignore[reportPrivateUsage]
    _packet,  # pyright: ignore[reportPrivateUsage]
)
from clinical_extraction_baselines import (
    LiteralRule,
    literal_baseline,
    structured_only,
    supplemented_baseline,
)
from clinical_extraction_eval import (
    Document,
    Evidence,
    Facts,
    PairedMetrics,
    benchmark_digest,
    paired_score,
    score,
)
from clinical_extraction_run import decode_response
from model_eval import verify_artifact

Record = dict[str, Any]
ROOT = Path(__file__).resolve().parents[1]
TARGET = "sweating"
SOURCE_FIELDS = {"EVENT_COMMENTS", "PATIENT_COMMENTS"}
MAX_JSON_BYTES = 32 * 1024 * 1024
ASSERTIONS = {"present", "absent", "uncertain"}
TIMES = {"current", "historical", "unknown"}
SUBJECTS = {"patient", "other", "unknown"}
LABEL_STATUSES = ("ambiguous", "evidence", "excluded", "no_nominated_fact")
GROUPING_BASES = ("conservative_possible_overlap", "reviewed_event", "reviewed_report")
PRESERVED_FILES = {
    "packet": ("private-index.json", "v01-annotation-packet-v2"),
    "first_pass_a": ("first-pass-a.json", "v01-first-pass-v2"),
    "first_pass_b": ("first-pass-b.json", "v01-first-pass-v2"),
    "mapping": ("mapping.json", "v01-source-mapping-v2"),
    "adjudication": ("adjudication.json", "v01-adjudication-v2"),
}
ROLE_KEYS = ("first_pass_a", "first_pass_b", "mapping", "adjudication")
LABEL_FIELDS = {"document_id", "status", "evidence", "reason", "seconds"}
SOURCE_COVERAGE_FIELDS = {
    "source_records",
    "source_sting_records",
    "eligible_sting_records",
    "records_with_comments",
    "records_without_comments",
    "selected_documents",
    "documents_by_source_field",
}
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
AGENT_REFERENCE_FIELDS = {
    "schema",
    "target",
    "benchmark_sha256",
    "documents",
    "reference",
    "development_labels",
    "excluded_document_ids",
    "structured_observations",
    "source_coverage",
    "input_sha256",
    "clinical_admission",
    "reference_kind",
    "comparison_interpretation",
    "reviewer_provenance",
    "agent_session_isolation_proven",
    "agent_execution_records_verified",
    "independent_errors_proven",
    "adjudication_session_reused",
    "clinical_accuracy_validated",
    "human_workload_estimated",
    "timing_semantics",
}
NONCLAIM_FALSE_FLAGS = (
    "clinical_admission",
    "clinical_accuracy_validated",
    "human_workload_estimated",
    "independent_errors_proven",
    "agent_session_isolation_proven",
    "agent_execution_records_verified",
)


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
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")


def _unique(pairs: list[tuple[str, object]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_token: str) -> NoReturn:
    raise ValueError("non-finite JSON constant")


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
    return _record(
        json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_reject_constant,
        )
    )


def _seconds(value: object) -> float:
    if type(value) not in (int, float):
        raise ValueError("valid elapsed seconds required")
    try:
        number = float(cast(int | float, value))
    except OverflowError:
        raise ValueError("valid elapsed seconds required") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError("valid elapsed seconds required")
    return 0.0 if number == 0 else number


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


def _load_rules(rules_path: Path, expected_sha256: str) -> tuple[LiteralRule, ...]:
    payload = _decode(_bytes(rules_path, expected_sha256))
    _record(payload, {"schema", "target", "rules"})
    if payload["schema"] != "v01-literal-rules-v1" or payload["target"] != TARGET:
        raise ValueError("unexpected literal rule schema or target")
    raw_rules = payload["rules"]
    if not isinstance(raw_rules, list) or not raw_rules:
        raise ValueError("nonempty literal rules list required")
    rules: list[LiteralRule] = []
    seen: set[LiteralRule] = set()
    for item in cast(list[object], raw_rules):
        row = _record(item, {"literal", "assertion", "time", "subject"})
        literal = _text(row["literal"])
        assertion = _text(row["assertion"])
        time_val = _text(row["time"])
        subject = _text(row["subject"])
        if assertion not in ASSERTIONS or time_val not in TIMES or subject not in SUBJECTS:
            raise ValueError("invalid literal rule category")
        rule = LiteralRule(literal, assertion, time_val, subject)
        if rule in seen:
            raise ValueError("duplicate literal rule")
        seen.add(rule)
        rules.append(rule)
    return tuple(rules)


def _index_units(value: object, keys: set[str]) -> dict[str, Record]:
    if not isinstance(value, list) or not value:
        raise ValueError("nonempty unit inventory required")
    indexed: dict[str, Record] = {}
    for item in cast(list[object], value):
        row = _record(item, keys)
        doc_id = _text(row["document_id"])
        if doc_id in indexed:
            raise ValueError("duplicate unit identifier")
        indexed[doc_id] = row
    return indexed


def _validate_reviewer(value: object) -> Record:
    reviewer = _record(value, AGENT_IDENTITY_FIELDS)
    if reviewer["kind"] != "agent":
        raise ValueError("agent reviewer provenance required")
    for field in ("reviewer_id", "provider", "model", "runtime", "session_id", "completed_at"):
        _text(reviewer[field])
    for field in ("model_revision", "run_id"):
        if reviewer[field] is not None:
            _text(reviewer[field])
    for field in ("prompt_sha256", "execution_record_sha256"):
        _sha(reviewer[field])
    if reviewer["elapsed_seconds"] is not None:
        _seconds(reviewer["elapsed_seconds"])
    return reviewer


def _validate_source_coverage(value: object, packet_docs: dict[str, Record]) -> Record:
    coverage = _record(value, SOURCE_COVERAGE_FIELDS)
    for key in SOURCE_COVERAGE_FIELDS - {"documents_by_source_field"}:
        if type(coverage[key]) is not int or coverage[key] < 0:
            raise ValueError("invalid source coverage count")
    by_field = _record(coverage["documents_by_source_field"], SOURCE_FIELDS)
    observed = Counter(row["source_field"] for row in packet_docs.values())
    if (
        any(
            type(by_field[field]) is not int or by_field[field] != observed[field]
            for field in SOURCE_FIELDS
        )
        or coverage["selected_documents"] != len(packet_docs)
        or coverage["records_with_comments"]
        != len({_text(row["source_key"]) for row in packet_docs.values()})
        or coverage["eligible_sting_records"]
        != coverage["records_with_comments"] + coverage["records_without_comments"]
        or not (
            coverage["source_records"]
            >= coverage["source_sting_records"]
            >= coverage["eligible_sting_records"]
        )
    ):
        raise ValueError("source coverage conservation failed")
    return {
        "source_records": coverage["source_records"],
        "source_sting_records": coverage["source_sting_records"],
        "eligible_sting_records": coverage["eligible_sting_records"],
        "records_with_comments": coverage["records_with_comments"],
        "records_without_comments": coverage["records_without_comments"],
        "selected_documents": coverage["selected_documents"],
        "documents_by_source_field": {field: by_field[field] for field in sorted(SOURCE_FIELDS)},
    }


def _label_tuple(row: Record, text: str) -> tuple[str, Evidence | None]:
    status = row["status"]
    if not isinstance(status, str) or status not in LABEL_STATUSES:
        raise ValueError("invalid unit status")
    evidence = decode_response(json.dumps(row["evidence"], allow_nan=False))
    if (status == "evidence") != (evidence is not None):
        raise ValueError("unit status and evidence disagree")
    if evidence is not None and (
        not 0 <= evidence.start < evidence.end <= len(text)
        or text[evidence.start : evidence.end] != evidence.literal
        or evidence.assertion not in ASSERTIONS
        or evidence.time not in TIMES
        or evidence.subject not in SUBJECTS
    ):
        raise ValueError("invalid unit evidence span or category")
    return status, evidence


def _agreement_summary(
    doc_ids: list[str],
    packet_docs: dict[str, Record],
    pass_a: dict[str, Record],
    pass_b: dict[str, Record],
    adjudication: dict[str, Record],
) -> Record:
    exact = 0
    same_status_diff_evidence = 0
    diff_status = 0
    a_counts: Counter[str] = Counter()
    b_counts: Counter[str] = Counter()
    matched_both = 0
    matched_a = 0
    matched_b = 0
    differed_both = 0
    for doc_id in doc_ids:
        text = _text(packet_docs[doc_id]["text"])
        a_status, a_ev = _label_tuple(pass_a[doc_id], text)
        b_status, b_ev = _label_tuple(pass_b[doc_id], text)
        adj_status, adj_ev = _label_tuple(adjudication[doc_id], text)
        a_counts[a_status] += 1
        b_counts[b_status] += 1
        if (a_status, a_ev) == (b_status, b_ev):
            exact += 1
        elif a_status == b_status:
            same_status_diff_evidence += 1
        else:
            diff_status += 1
        eq_a = (adj_status, adj_ev) == (a_status, a_ev)
        eq_b = (adj_status, adj_ev) == (b_status, b_ev)
        if eq_a and eq_b:
            matched_both += 1
        elif eq_a:
            matched_a += 1
        elif eq_b:
            matched_b += 1
        else:
            differed_both += 1
    total = len(doc_ids)
    return {
        "documents": total,
        "exact_agreement": exact,
        "status_agreement_evidence_mismatch": same_status_diff_evidence,
        "status_disagreement": diff_status,
        "exact_agreement_rate": exact / total,
        "first_pass_a_status_counts": {status: a_counts[status] for status in LABEL_STATUSES},
        "first_pass_b_status_counts": {status: b_counts[status] for status in LABEL_STATUSES},
        "adjudication_alignment": {
            "matched_both_first_passes": matched_both,
            "matched_first_pass_a_only": matched_a,
            "matched_first_pass_b_only": matched_b,
            "differed_from_both_first_passes": differed_both,
        },
    }


def _role_resource_summary(reviewer: Record, units: dict[str, Record]) -> Record:
    elapsed = reviewer["elapsed_seconds"]
    elapsed_value = None if elapsed is None else _seconds(elapsed)
    observed_values: list[float] = []
    unavailable = 0
    for row in units.values():
        value = row["seconds"]
        if value is None:
            unavailable += 1
        else:
            observed_values.append(_seconds(value))
    total: float | None = None
    if unavailable == 0:
        try:
            computed = math.fsum(observed_values)
        except OverflowError:
            raise ValueError("elapsed seconds sum overflow") from None
        total = 0.0 if computed == 0 else computed
    return {
        "elapsed_seconds": elapsed_value,
        "unit_seconds_observed_count": len(observed_values),
        "unit_seconds_unavailable_count": unavailable,
        "unit_seconds_total": total,
        "model_revision_available": reviewer["model_revision"] is not None,
        "run_id_available": reviewer["run_id"] is not None,
    }


def _serialize_paired(metrics: PairedMetrics) -> Record:
    out: Record = dict(metrics)
    delta_range = metrics["leave_one_group_out_delta_range"]
    out["leave_one_group_out_delta_range"] = None if delta_range is None else list(delta_range)
    out["additional_exact_evidence_matches"] = (
        metrics["candidate"]["tp"] - metrics["baseline"]["tp"]
    )
    out["correct_empty_abstention_gains"] = (
        metrics["candidate"]["correct_empty"] - metrics["baseline"]["correct_empty"]
    )
    return out


def _validate_and_load_reference(
    received_dir: Path, expected_reference_sha256: str
) -> tuple[Record, dict[str, Document], Facts, dict[str, Record]]:
    if received_dir.resolve() != received_dir.absolute() or not received_dir.is_dir():
        raise ValueError("regular private directory required")
    ref = _decode(_bytes(received_dir / "agent-reference.json", expected_reference_sha256))
    _record(ref, AGENT_REFERENCE_FIELDS)
    if (
        ref["schema"] != "v01-agent-adjudicated-reference-v1"
        or ref["target"] != TARGET
        or ref["reference_kind"] != "agent_adjudicated_source_documentation"
        or ref["comparison_interpretation"] != "agreement_with_agent_reference"
        or ref["timing_semantics"] != "declared_agent_elapsed_seconds_or_unavailable"
        or ref["structured_observations"] != []
    ):
        raise ValueError("unexpected agent reference contract")
    if any(ref[flag] is not False for flag in NONCLAIM_FALSE_FLAGS):
        raise ValueError("agent reference non-claim flags must remain false")
    if type(ref["adjudication_session_reused"]) is not bool:
        raise ValueError("invalid adjudication session reuse flag")
    benchmark_sha = _sha(ref["benchmark_sha256"])

    raw_docs = _record(ref["documents"])
    documents: dict[str, Document] = {}
    for doc_id, value in raw_docs.items():
        doc_rec = _record(value, {"group", "partition", "text"})
        documents[_text(doc_id)] = Document(
            _text(doc_rec["group"]), _text(doc_rec["partition"]), _text(doc_rec["text"])
        )

    raw_reference = ref["reference"]
    if not isinstance(raw_reference, list) or not raw_reference:
        raise ValueError("nonempty evaluation reference required")
    reference: Facts = {}
    for item in cast(list[object], raw_reference):
        row = _record(item, {"document_id", "field", "evidence"})
        doc_id = _text(row["document_id"])
        field = _text(row["field"])
        if field != TARGET or (doc_id, field) in reference:
            raise ValueError("invalid or duplicate reference unit")
        reference[(doc_id, field)] = decode_response(json.dumps(row["evidence"], allow_nan=False))
    if benchmark_digest(documents, reference) != benchmark_sha:
        raise ValueError("agent reference benchmark digest mismatch")

    input_hashes = _record(ref["input_sha256"], set(PRESERVED_FILES))
    preserved: dict[str, Record] = {}
    for key, (filename, expected_schema) in PRESERVED_FILES.items():
        expected_hash = _sha(input_hashes[key])
        loaded = _decode(_bytes(received_dir / filename, expected_hash))
        supported_schemas = {expected_schema}
        if key == "mapping":
            supported_schemas.add(MAPPING_V3_SCHEMA)
        schema = loaded.get("schema")
        if not isinstance(schema, str) or schema not in supported_schemas:
            raise ValueError("preserved intake schema mismatch")
        if key != "packet" and loaded.get("packet_sha256") != input_hashes["packet"]:
            raise ValueError("preserved intake packet binding mismatch")
        preserved[key] = loaded

    if preserved["packet"].get("review_kind") != "agent":
        raise ValueError("preserved packet review kind mismatch")
    if (
        preserved["first_pass_a"].get("isolated_first_pass") is not True
        or preserved["first_pass_b"].get("isolated_first_pass") is not True
    ):
        raise ValueError("isolated first-pass declaration required")
    if preserved["mapping"].get("locked") is not True:
        raise ValueError("mapping and partitions must be locked")

    adjudication = preserved["adjudication"]
    if adjudication.get("mapping_sha256") != input_hashes["mapping"] or adjudication.get(
        "first_pass_sha256"
    ) != [input_hashes["first_pass_a"], input_hashes["first_pass_b"]]:
        raise ValueError("preserved adjudication hash bindings mismatch")

    provenance = _record(ref["reviewer_provenance"], set(ROLE_KEYS))
    validated_roles: dict[str, Record] = {}
    for role in ROLE_KEYS:
        validated = _validate_reviewer(provenance[role])
        if validated != preserved[role].get("reviewer"):
            raise ValueError("reviewer provenance mismatch with preserved file")
        validated_roles[role] = validated
    for field in ("reviewer_id", "session_id"):
        if (
            validated_roles["first_pass_a"][field].strip().casefold()
            == validated_roles["first_pass_b"][field].strip().casefold()
        ):
            raise ValueError("first passes require distinct reviewers and sessions")
    adj_session = validated_roles["adjudication"]["session_id"].strip().casefold()
    prior_sessions = {
        validated_roles[role]["session_id"].strip().casefold()
        for role in ("first_pass_a", "first_pass_b", "mapping")
    }
    if (adj_session in prior_sessions) != ref["adjudication_session_reused"]:
        raise ValueError("adjudication session reuse mismatch")

    if ref["source_coverage"] != preserved["packet"].get("source_coverage"):
        raise ValueError("source coverage mismatch with preserved packet")
    return ref, documents, reference, preserved


def evaluate_agent_reference(
    received_dir: Path,
    rules_path: Path,
    output_dir: Path,
    *,
    expected_reference_sha256: str,
    expected_rules_sha256: str,
) -> Record:
    """Evaluate frozen literal rules against a hash-pinned private agent reference."""
    rules = _load_rules(rules_path, expected_rules_sha256)
    ref, documents, reference, preserved = _validate_and_load_reference(
        received_dir, expected_reference_sha256
    )

    # Reuse intake semantics as well as byte pins. A self-consistent reference
    # must not split known related source records/reports/events/people.
    packet_docs = _packet(preserved["packet"], "agent")
    validated_coverage = _validate_source_coverage(ref["source_coverage"], packet_docs)

    pass_a_units = _index_units(preserved["first_pass_a"].get("units"), LABEL_FIELDS)
    pass_b_units = _index_units(preserved["first_pass_b"].get("units"), LABEL_FIELDS)
    mapping_units = _mapping(
        preserved["mapping"], packet_docs, ref["input_sha256"]["packet"], "agent"
    )
    adj_units = _index_units(preserved["adjudication"].get("units"), LABEL_FIELDS)
    all_ids = set(packet_docs)
    if any(
        set(units) != all_ids for units in (pass_a_units, pass_b_units, mapping_units, adj_units)
    ):
        raise ValueError("preserved intake inventories disagree")

    excluded_raw = ref["excluded_document_ids"]
    if not isinstance(excluded_raw, list):
        raise ValueError("invalid excluded document list")
    excluded_list = [_text(item) for item in cast(list[object], excluded_raw)]
    excluded_ids = set(excluded_list)
    if len(excluded_ids) != len(excluded_list):
        raise ValueError("duplicate excluded document identifier")

    admitted_ids = set(documents)
    if admitted_ids & excluded_ids or (admitted_ids | excluded_ids) != all_ids:
        raise ValueError("admitted and excluded partition mismatch")

    dev_labels_raw = ref["development_labels"]
    if not isinstance(dev_labels_raw, list):
        raise ValueError("invalid development labels")
    dev_labels: dict[str, Record] = {}
    for item in cast(list[object], dev_labels_raw):
        row = _record(item, LABEL_FIELDS)
        doc_id = _text(row["document_id"])
        if doc_id in dev_labels:
            raise ValueError("duplicate development label")
        dev_labels[doc_id] = row
    dev_ids = set(dev_labels)
    eval_ids = {doc_id for doc_id, _ in reference}
    if dev_ids & eval_ids or (dev_ids | eval_ids) != admitted_ids:
        raise ValueError("development and evaluation partition mismatch")

    basis_counts: Counter[str] = Counter()
    dev_groups: set[str] = set()
    eval_groups: set[str] = set()
    for doc_id, row in mapping_units.items():
        status = row["status"]
        text = packet_docs[doc_id]["text"]
        if doc_id in excluded_ids:
            if status != "excluded" or _label_tuple(adj_units[doc_id], text) != ("excluded", None):
                raise ValueError("excluded mapping and adjudication disagree")
            continue
        if status != "admitted":
            raise ValueError("mapping admission disagrees with reference")
        basis = row["group_basis"]
        if not isinstance(basis, str) or basis not in GROUPING_BASES:
            raise ValueError("unsupported grouping basis")
        basis_counts[basis] += 1
        doc = documents[doc_id]
        if doc.text != text:
            raise ValueError("reference text disagrees with preserved packet")
        if row["group_id"] != doc.group or row["partition"] != doc.partition:
            raise ValueError("mapping group or partition disagrees with reference")
        adj_status, adj_ev = _label_tuple(adj_units[doc_id], text)
        if doc.partition == "evaluation":
            eval_groups.add(doc.group)
            expected_ev = reference[(doc_id, TARGET)]
            if adj_ev != expected_ev or adj_status != (
                "evidence" if expected_ev is not None else "no_nominated_fact"
            ):
                raise ValueError("adjudication evidence disagrees with reference")
        else:
            dev_groups.add(doc.group)
            if adj_status not in {"evidence", "no_nominated_fact"} or (
                dev_labels[doc_id] != adj_units[doc_id]
            ):
                raise ValueError("development adjudication disagrees with reference")

    benchmark_sha = _sha(ref["benchmark_sha256"])
    eval_units = set(reference.keys())
    structured_preds = structured_only(eval_units, {})
    literal_preds = literal_baseline(documents, eval_units, {TARGET: rules})
    supplemented_preds = supplemented_baseline(documents, eval_units, {}, {TARGET: rules})

    scores = {
        "structured_only": score(documents, reference, structured_preds, benchmark_sha)[TARGET],
        "literal_baseline": score(documents, reference, literal_preds, benchmark_sha)[TARGET],
        "supplemented_baseline": score(documents, reference, supplemented_preds, benchmark_sha)[
            TARGET
        ],
    }
    paired = {
        "structured_only_vs_literal_baseline": _serialize_paired(
            paired_score(documents, reference, structured_preds, literal_preds, benchmark_sha)[
                TARGET
            ]
        ),
        "structured_only_vs_supplemented_baseline": _serialize_paired(
            paired_score(documents, reference, structured_preds, supplemented_preds, benchmark_sha)[
                TARGET
            ]
        ),
    }

    provenance = _record(ref["reviewer_provenance"])
    rev_a = _record(provenance["first_pass_a"])
    rev_b = _record(provenance["first_pass_b"])
    same_model = (
        _text(rev_a["provider"]).strip().casefold(),
        _text(rev_a["model"]).strip().casefold(),
    ) == (
        _text(rev_b["provider"]).strip().casefold(),
        _text(rev_b["model"]).strip().casefold(),
    )

    role_units = {
        "first_pass_a": pass_a_units,
        "first_pass_b": pass_b_units,
        "mapping": mapping_units,
        "adjudication": adj_units,
    }
    evaluation: Record = {
        "schema": "v01-agent-reference-evaluation-v1",
        "status": "private_agent_reference_evaluated",
        "target": TARGET,
        "agent_reference_sha256": expected_reference_sha256,
        "agent_reference_schema": ref["schema"],
        "reference_kind": ref["reference_kind"],
        "comparison_interpretation": ref["comparison_interpretation"],
        "timing_semantics": ref["timing_semantics"],
        "benchmark_sha256": benchmark_sha,
        "input_sha256": ref["input_sha256"],
        "rules_sha256": expected_rules_sha256,
        "rule_count": len(rules),
        "source_coverage": validated_coverage,
        "partition_summary": {
            "packet_documents": len(all_ids),
            "admitted_documents": len(admitted_ids),
            "excluded_documents": len(excluded_ids),
            "development_documents": len(dev_ids),
            "evaluation_documents": len(eval_ids),
            "development_groups": len(dev_groups),
            "evaluation_groups": len(eval_groups),
            "evaluation_reference_evidence": sum(ev is not None for ev in reference.values()),
            "evaluation_reference_no_nominated_fact": sum(ev is None for ev in reference.values()),
            "grouping_basis_counts": {basis: basis_counts[basis] for basis in GROUPING_BASES},
        },
        "scores": scores,
        "paired_comparisons": paired,
        "inter_agent_agreement": {
            "all_packet_documents": _agreement_summary(
                sorted(all_ids), packet_docs, pass_a_units, pass_b_units, adj_units
            ),
            "evaluation_documents": _agreement_summary(
                sorted(eval_ids), packet_docs, pass_a_units, pass_b_units, adj_units
            ),
        },
        "agent_resources": {
            "same_provider_and_model_first_passes": same_model,
            "adjudication_session_reused": ref["adjudication_session_reused"],
            "roles": {
                role: _role_resource_summary(_record(provenance[role]), role_units[role])
                for role in ROLE_KEYS
            },
        },
        "clinical_admission": False,
        "clinical_accuracy_validated": False,
        "human_workload_estimated": False,
        "independent_errors_proven": False,
        "agent_session_isolation_proven": False,
        "agent_execution_records_verified": False,
        "semantic_unsupportedness_measured": False,
        "public_release_approved": False,
        "interpretation_notes": {
            "semantic_unsupportedness": (
                "Exact-match false positives or span differences do not establish semantic "
                "unsupportedness; a separately prespecified agent source audit is required."
            ),
            "null_agreement": (
                "Correct-empty agreement from explicit abstention in place of omission is not "
                "newly recovered clinical information."
            ),
            "group_deletion_range": (
                "Leave-one-group-out delta range is descriptive sensitivity only, not an "
                "inferential confidence interval."
            ),
        },
    }
    encoded = _encode(evaluation)
    _write_private(output_dir, {"agent-evaluation.json": encoded})
    return {**evaluation, "evaluation_sha256": _digest(encoded)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="v01_agent_reference_eval", description=__doc__)
    parser.add_argument("--received-dir", type=Path, required=True)
    parser.add_argument("--reference-sha256", required=True)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--rules-sha256", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = evaluate_agent_reference(
            args.received_dir,
            args.rules,
            args.output_dir,
            expected_reference_sha256=args.reference_sha256,
            expected_rules_sha256=args.rules_sha256,
        )
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except (OSError, ValueError, UnicodeError):
        print(
            json.dumps(
                {
                    "schema": "v01-agent-reference-evaluation-v1",
                    "status": "failed",
                    "reason": "private_evaluation_input_or_output_validation_failed",
                },
                sort_keys=True,
                allow_nan=False,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
