"""Offline single-fact clinical extraction benchmark; no model or data loader."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from typing import TypedDict


@dataclass(frozen=True)
class Document:
    group: str
    partition: str
    text: str


@dataclass(frozen=True)
class Evidence:
    start: int
    end: int
    literal: str
    assertion: str
    time: str
    subject: str


Facts = dict[tuple[str, str], Evidence | None]


class Metrics(TypedDict):
    tp: int
    fp: int
    fn: int
    correct_empty: int
    missing: int
    abstained: int
    span_errors: int
    assertion_errors: int
    time_errors: int
    subject_errors: int
    precision: float | None
    recall: float | None
    f1: float | None


def _validate_evidence(document: Document, evidence: Evidence) -> None:
    if not 0 <= evidence.start < evidence.end <= len(document.text):
        raise ValueError("invalid source span")
    if document.text[evidence.start : evidence.end] != evidence.literal:
        raise ValueError("source literal mismatch")
    if evidence.assertion not in {"present", "absent", "uncertain"}:
        raise ValueError("invalid assertion")
    if evidence.time not in {"current", "historical", "unknown"}:
        raise ValueError("invalid time")
    if evidence.subject not in {"patient", "other", "unknown"}:
        raise ValueError("invalid subject")


def benchmark_digest(documents: dict[str, Document], reference: Facts) -> str:
    """Validate grouped partitions and bind the complete reference denominator."""
    partitions: dict[str, str] = {}
    evaluation: set[str] = set()
    for name, document in documents.items():
        if not name or not document.group or not document.text:
            raise ValueError("empty document identifier, group or text")
        if document.partition not in {"development", "evaluation"}:
            raise ValueError("invalid partition")
        if partitions.setdefault(document.group, document.partition) != document.partition:
            raise ValueError("group crosses partitions")
        if document.partition == "evaluation":
            evaluation.add(name)
    if not evaluation or {name for name, _ in reference} != evaluation:
        raise ValueError("reference must cover exactly the evaluation documents")
    for (name, field), evidence in reference.items():
        if not field:
            raise ValueError("empty field")
        if evidence is not None:
            _validate_evidence(documents[name], evidence)
    payload = {
        "schema": "clinical-extraction-eval-v1",
        "documents": [(name, asdict(doc)) for name, doc in sorted(documents.items())],
        "reference": [
            (name, field, None if evidence is None else asdict(evidence))
            for (name, field), evidence in sorted(reference.items())
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def score(
    documents: dict[str, Document], reference: Facts, predictions: Facts, expected_digest: str
) -> dict[str, Metrics]:
    """Count exact evidence matches, not semantic entailment or clinical truth."""
    if benchmark_digest(documents, reference) != expected_digest:
        raise ValueError("benchmark digest mismatch")
    if not predictions.keys() <= reference.keys():
        raise ValueError("prediction outside locked reference")
    counts: dict[str, Counter[str]] = {}
    for (name, field), truth in reference.items():
        key = (name, field)
        predicted = predictions.get(key)
        count = counts.setdefault(field, Counter())
        if key not in predictions:
            count["missing"] += 1
        elif predicted is None:
            count["abstained"] += 1
            if truth is None:
                count["correct_empty"] += 1
        else:
            _validate_evidence(documents[name], predicted)
        if predicted is not None and predicted == truth:
            count["tp"] += 1
        else:
            count["fp"] += int(predicted is not None)
            count["fn"] += int(truth is not None)
        if predicted is not None and truth is not None:
            count["span_errors"] += int(
                (predicted.start, predicted.end) != (truth.start, truth.end)
            )
            count["assertion_errors"] += int(predicted.assertion != truth.assertion)
            count["time_errors"] += int(predicted.time != truth.time)
            count["subject_errors"] += int(predicted.subject != truth.subject)
    return {
        field: {
            "tp": c["tp"],
            "fp": c["fp"],
            "fn": c["fn"],
            "correct_empty": c["correct_empty"],
            "missing": c["missing"],
            "abstained": c["abstained"],
            "span_errors": c["span_errors"],
            "assertion_errors": c["assertion_errors"],
            "time_errors": c["time_errors"],
            "subject_errors": c["subject_errors"],
            "precision": _ratio(c["tp"], c["tp"] + c["fp"]),
            "recall": _ratio(c["tp"], c["tp"] + c["fn"]),
            "f1": _ratio(2 * c["tp"], 2 * c["tp"] + c["fp"] + c["fn"]),
        }
        for field, c in sorted(counts.items())
    }
