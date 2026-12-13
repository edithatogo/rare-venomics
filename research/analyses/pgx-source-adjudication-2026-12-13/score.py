"""Compare unchanged stored predictions with a separately frozen private reference."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CLASSES = ("affirmed", "negated", "hypothetical", "hypothetical_negated")
METHODS = ("all_affirmed", "sentence_cues")
REQUIRED_FILES = frozenset(
    [
        "extension/protocol.json",
        "extension/instructions.md",
        "extension/blind-inventory.json",
        "extension/procedure-freeze.json",
        "extension/prospective-review.json",
        "extension/prospective-review-blank-cell-addendum.json",
        "extension/reviewer-assignments.json",
        "extension/first-pass-a.json",
        "extension/first-pass-b.json",
        "extension/adjudication.json",
        "extension/reference-review.json",
        "extension/scorer-code-review-final.json",
        "materialization.json",
        "original-scientific-use/benchmark-format-v2.py",
        "original-scientific-use/results-v2/predictions-before-gold.json",
    ]
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def verify(path: Path, pin: dict[str, Any]) -> None:
    if path.is_symlink() or path.stat().st_size != pin["bytes"] or sha(path) != pin["sha256"]:
        raise ValueError("input identity mismatch")


def indexed(rows: list[dict[str, Any]], field: str) -> dict[tuple[str, str], dict[str, Any]]:
    values = {(row["document"], row[field]): row for row in rows}
    if len(values) != len(rows):
        raise ValueError("duplicate review unit")
    return values


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def private_output(path: Path) -> Path:
    path = path.absolute()
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise ValueError("private output must be new under an existing directory")
    for ancestor in path.parents:
        if ancestor.is_symlink() or (ancestor / ".git").exists():
            raise ValueError("private output cannot use a linked or Git ancestor")
    return path


def write_private(path: Path, value: Any) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def public_resources(identity: dict[str, Any]) -> dict[str, Any]:
    required = {
        "agent_name",
        "provider",
        "model",
        "model_revision",
        "human",
        "started_at_utc",
        "completed_at_utc",
        "elapsed_seconds",
    }
    execution_keys = {"provider_execution_id", "provider_execution_identifier"}
    if not required <= identity.keys() or identity.keys() - required - execution_keys:
        raise ValueError("unexpected reviewer provenance fields")
    if len(identity.keys() & execution_keys) > 1 or identity["human"] is not False:
        raise ValueError("invalid agent provenance")
    if not isinstance(identity["agent_name"], str) or not re.fullmatch(
        r"/root/[a-z0-9_]+", identity["agent_name"]
    ):
        raise ValueError("invalid agent identity")
    for name in ("provider", "model", "model_revision", *execution_keys):
        value = identity.get(name)
        if value is not None and (not isinstance(value, str) or not 0 < len(value) <= 128):
            raise ValueError("invalid model provenance")
    for name in ("started_at_utc", "completed_at_utc"):
        stamp = datetime.fromisoformat(identity[name])
        if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
            raise ValueError("review timestamp is not UTC")
    elapsed = identity["elapsed_seconds"]
    if elapsed is not None and (
        type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
    ):
        raise ValueError("invalid declared agent time")
    return {
        **{key: identity[key] for key in sorted(required)},
        "provider_execution_id": identity.get(
            "provider_execution_id", identity.get("provider_execution_identifier")
        ),
    }


def run(root: Path, freeze_path: Path, output: Path, freeze_sha256: str) -> dict[str, Any]:
    started = datetime.now(UTC).isoformat()
    output = private_output(output)
    if not re.fullmatch(r"[0-9a-f]{64}", freeze_sha256) or sha(freeze_path) != freeze_sha256:
        raise ValueError("externally supplied evaluation freeze mismatch")
    freeze = load(freeze_path)
    if freeze["status"] != "evaluation_frozen" or sha(Path(__file__)) != freeze["analysis_sha256"]:
        raise ValueError("analysis freeze mismatch")
    if set(freeze["files"]) != REQUIRED_FILES:
        raise ValueError("evaluation freeze does not bind the complete required file set")
    for name, pin in freeze["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid frozen input path")
        verify(root / name, pin)
    code_review = load(root / "extension/scorer-code-review-final.json")
    if code_review["status"] != "accepted" or code_review["analysis_sha256"] != sha(Path(__file__)):
        raise ValueError("final scorer review is not accepted for these bytes")
    reference_review = load(root / "extension/reference-review.json")
    if (
        reference_review["status"] != "accepted"
        or reference_review["adjudication_sha256"] != sha(root / "extension/adjudication.json")
        or reference_review["predictions_seen"] is not False
    ):
        raise ValueError("final reference review is not accepted for these bytes")
    protocol = load(root / "extension/protocol.json")
    for name, pin in protocol["inputs"].items():
        verify(root / name, pin)
    inventory = load(root / "extension/blind-inventory.json")
    if len(inventory["files"]) != 24:
        raise ValueError("blind source inventory differs")
    for row in inventory["files"]:
        verify(root / "blind-source-review" / row["path"], row)

    sources = indexed(read_csv(root / "blind-source-review/held-relations.csv"), "relation_id")
    notes = indexed(read_csv(root / "blind-source-review/source-notes.csv"), "note_id")
    if len(sources) != 36 or len(notes) != 31:
        raise ValueError("selected family differs")
    document_rows = read_csv(root / "blind-source-review/held-documents.csv")
    documents = {row["document"]: row for row in document_rows}
    if (
        len(documents) != len(document_rows)
        or len(documents) != 9
        or len({row["pmid"] for row in documents.values()}) != 9
        or {row["document"] for row in sources.values()} != documents.keys()
    ):
        raise ValueError("selected document and PMID inventory differs")
    for document, source_document in documents.items():
        relation_ids = {
            row["relation_id"] for row in sources.values() if row["document"] == document
        }
        expected_ids = json.loads(source_document["all_relation_ids_json"])
        if (
            relation_ids != set(expected_ids)
            or len(expected_ids) != len(relation_ids)
            or len(relation_ids) != int(source_document["held_relations"])
        ):
            raise ValueError("document relation inventory differs")
    for source in sources.values():
        source_document = documents[source["document"]]
        if any(
            source[field] != source_document[field]
            for field in ("pmid", "source_text_sha256", "source_annotation_sha256")
        ):
            raise ValueError("source relation and document identities differ")
    reviews = {
        role: load(root / "extension" / filename)
        for role, filename in (
            ("a", "first-pass-a.json"),
            ("b", "first-pass-b.json"),
            ("adjudication", "adjudication.json"),
        )
    }
    relation_reviews = {}
    for role, review in reviews.items():
        if review["predictions_seen"] is not False:
            raise ValueError("reviewer saw stored predictions")
        if review["protocol_sha256"] != sha(root / "extension/protocol.json"):
            raise ValueError("review procedure mismatch")
        current = indexed(review["relations"], "relation_id")
        if current.keys() != sources.keys():
            raise ValueError("incomplete relation review")
        if indexed(review["notes"], "note_id").keys() != notes.keys():
            raise ValueError("incomplete note review")
        if any(
            row["label"] not in (*CLASSES, "unresolved") or not row["rationale"].strip()
            for row in current.values()
        ):
            raise ValueError("invalid label or missing rationale")
        if role in {"a", "b"} and review["other_review_seen"] is not False:
            raise ValueError("first pass was not procedurally isolated")
        relation_reviews[role] = current
    adjudication = reviews["adjudication"]
    if adjudication["first_pass_sha256"] != {
        role: sha(root / "extension" / f"first-pass-{role}.json") for role in ("a", "b")
    }:
        raise ValueError("adjudication first-pass binding mismatch")

    benchmark_path = root / "original-scientific-use/benchmark-format-v2.py"
    spec = importlib.util.spec_from_file_location("frozen_pgx_summary", benchmark_path)
    if spec is None or spec.loader is None:
        raise ValueError("frozen summarizer unavailable")
    benchmark = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    for row in adjudication["notes"]:
        original = notes[(row["document"], row["note_id"])]
        code = original["value"].strip()
        expected = benchmark.MODALITIES.get(code) if original["target_kind"] == "relation" else None
        role = (
            "entity_comment"
            if original["target_kind"] != "relation"
            else "canonical_modality"
            if expected is not None
            else "noncanonical_relation_note"
        )
        if row["role"] != role or row["documented_label"] != expected:
            raise ValueError("source note semantics changed")

    predictions = load(root / "original-scientific-use/results-v2/predictions-before-gold.json")
    records = []
    private_rows = []
    final = relation_reviews["adjudication"]
    for key, source in sorted(sources.items()):
        prediction = predictions[source["document"]]
        if prediction["text_sha256"] != source["source_text_sha256"]:
            raise ValueError("stored prediction source differs")
        if prediction["pmid"] != source["pmid"]:
            raise ValueError("stored prediction dependence identity differs")
        if any(prediction[method] not in CLASSES for method in METHODS):
            raise ValueError("unknown frozen prediction")
        record = {
            "document": source["document"],
            "relation_id": source["relation_id"],
            "pmid": source["pmid"],
            "type": source["relation_type"],
            "gold_modality": final[key]["label"],
            **{method: prediction[method] for method in METHODS},
        }
        private_rows.append(record)
        if record["gold_modality"] != "unresolved":
            records.append(record)
    resources = {}
    for role, review in reviews.items():
        resources[role] = public_resources(review["reviewer"])
    result = {
        "schema": "pgx-held-agent-reference-results-v1",
        "status": "completed",
        "started_at_utc": started,
        "completed_at_utc": datetime.now(UTC).isoformat(),
        "evaluation_freeze_sha256": sha(freeze_path),
        "analysis_sha256": sha(Path(__file__)),
        "reference_kind": "new_agent_adjudicated_source_interpretation",
        "original_author_reference_and_partial_benchmark_changed": False,
        "stored_predictions_sha256": sha(
            root / "original-scientific-use/results-v2/predictions-before-gold.json"
        ),
        "predictor_rerun": False,
        "pooled_with_original_benchmark": False,
        "selected_relations": len(sources),
        "scored_relations": len(records),
        "unresolved_relations": len(sources) - len(records),
        "selected_documents": len({r["document"] for r in sources.values()}),
        "selected_pmids": len({r["pmid"] for r in sources.values()}),
        "source_notes_reviewed": len(notes),
        "note_role_counts": dict(sorted(Counter(r["role"] for r in adjudication["notes"]).items())),
        "initial_label_counts": {
            role: dict(sorted(Counter(r["label"] for r in values.values()).items()))
            for role, values in relation_reviews.items()
        },
        "initial_exact_agreement": sum(
            relation_reviews["a"][k]["label"] == relation_reviews["b"][k]["label"] for k in sources
        ),
        "adjudication_changed_from": {
            role: sum(values[k]["label"] != final[k]["label"] for k in sources)
            for role, values in relation_reviews.items()
            if role != "adjudication"
        },
        "methods": {method: benchmark.summarize(records, method) for method in METHODS},
        "relation_type_strata": {
            kind: {
                method: benchmark.summarize([r for r in records if r["type"] == kind], method)
                for method in METHODS
            }
            for kind in sorted({r["relation_type"] for r in sources.values()})
        },
        "unresolved_by_relation_type": dict(
            sorted(
                Counter(
                    r["type"] for r in private_rows if r["gold_modality"] == "unresolved"
                ).items()
            )
        ),
        "agent_resources": resources,
        "interpretation": "Metric keys retain the frozen summarizer's gold terminology, but their reference here is the new agent interpretation. Agreement is not independent human or clinical accuracy. Timings are declared agent wall time, not human review effort.",
        "population_intervals_or_tests": False,
        "clinical_adr_eligibility_established": False,
    }
    output.mkdir(mode=0o700, exist_ok=False)
    write_private(output / "private-comparison-rows.json", private_rows)
    result["private_comparison_rows_sha256"] = sha(output / "private-comparison-rows.json")
    write_private(output / "results.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("freeze", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    result = run(args.root, args.freeze, args.output, args.freeze_sha256)
    print(
        json.dumps(
            {
                "status": result["status"],
                "scored_relations": result["scored_relations"],
                "unresolved_relations": result["unresolved_relations"],
            }
        )
    )
