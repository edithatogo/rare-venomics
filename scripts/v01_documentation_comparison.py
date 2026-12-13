"""Run the frozen finite-source comparison using the existing offline methods.

Detailed predictions remain private. The separate semantic audit retains the
entire nominated inventory, including documents excluded from exact scoring.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

from clinical_annotation_intake import read_pinned_bytes, write_private_outputs
from clinical_extraction_baselines import (
    LiteralRule,
    literal_baseline,
    structured_only,
    supplemented_baseline,
)
from clinical_extraction_eval import Document, benchmark_digest, paired_score, score
from clinical_extraction_run import decode_response

ROOT = Path(__file__).resolve().parents[1]
IMPLEMENTATION = (
    "scripts/v01_documentation_comparison.py",
    "scripts/clinical_annotation_intake.py",
    "scripts/clinical_extraction_baselines.py",
    "scripts/clinical_extraction_eval.py",
    "scripts/clinical_extraction_run.py",
    "scripts/model_eval.py",
    "scripts/v01_source_presence.py",
)
Record = dict[str, Any]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def compare(packet: Record, reference: Record, specification: Record) -> tuple[Record, Record]:
    if reference["schema"] != "v01-agent-adjudicated-reference-v1":
        raise ValueError("unexpected reference schema")
    if reference["reference_kind"] != "agent_adjudicated_source_documentation":
        raise ValueError("agent reference required")
    documents = {name: Document(**row) for name, row in reference["documents"].items()}
    facts = {
        (row["document_id"], row["field"]): decode_response(json.dumps(row["evidence"]))
        for row in reference["reference"]
    }
    if (
        len(facts) != len(reference["reference"])
        or reference["structured_observations"]
        or set(facts) != {(name, "sweating") for name in documents}
        or len({doc.group for doc in documents.values()}) != 1
    ):
        raise ValueError("duplicate reference units or unexpected populated observations")
    benchmark = benchmark_digest(documents, facts)
    if benchmark != reference["benchmark_sha256"]:
        raise ValueError("reference benchmark changed")
    original = {row["document_id"]: row for row in packet["documents"]}
    excluded = reference["excluded_document_ids"]
    if (
        len(original) != len(packet["documents"])
        or set(original) != set(documents) | set(excluded)
        or set(documents) & set(excluded)
        or len(set(excluded)) != len(excluded)
        or any(doc.text != original[name]["text"] for name, doc in documents.items())
        or any(doc.partition != "evaluation" for doc in documents.values())
    ):
        raise ValueError("nomination or evaluation inventory changed")
    rule_spec = specification["deterministic_rules"]
    rules = {
        "sweating": tuple(
            LiteralRule(literal, rule_spec["assertion"], rule_spec["time"], rule_spec["subject"])
            for literal in rule_spec["literals"]
        )
    }
    full_documents = {
        name: Document("conservative-corpus-overlap", "evaluation", row["text"])
        for name, row in original.items()
    }
    full_units = {(name, "sweating") for name in full_documents}
    full = literal_baseline(full_documents, full_units, rules)
    units = set(facts)
    structured = structured_only(units, {})
    literal = {key: value for key, value in full.items() if key in units}
    supplemented = supplemented_baseline(documents, units, {}, rules)
    if literal != supplemented:
        raise ValueError("blank-stratum arm equality failed")
    predictions = {
        "structured_only": structured,
        "literal_baseline": literal,
        "supplemented_baseline": supplemented,
    }
    by_field: dict[str, object] = {}
    for field in sorted({row["source_field"] for row in original.values()}):
        selected = {
            name: doc for name, doc in documents.items() if original[name]["source_field"] == field
        }
        selected_facts = {key: value for key, value in facts.items() if key[0] in selected}
        if selected:
            bound = benchmark_digest(selected, selected_facts)
            by_field[field] = {
                "documents": len(selected),
                "metrics": score(
                    selected,
                    selected_facts,
                    {k: v for k, v in literal.items() if k in selected_facts},
                    bound,
                ),
            }
    private = {
        "schema": "v01-full-inventory-predictions-v1",
        "predictions": [
            {
                "document_id": name,
                "field": field,
                "reference_excluded": name in excluded,
                "evidence": asdict(value) if value else None,
            }
            for (name, field), value in sorted(full.items())
        ],
    }
    public = {
        "schema": "v01-documentation-comparison-v1",
        "source_coverage": packet["source_coverage"],
        "reference_kind": reference["reference_kind"],
        "nominated_documents": len(original),
        "scored_documents": len(documents),
        "excluded_documents": len(excluded),
        "distinct_source_records_with_exact_additions": len(
            {
                original[name]["source_key"]
                for (name, field), value in literal.items()
                if value is not None and value == facts[name, field]
            }
        ),
        "metrics": {
            name: score(documents, facts, values, benchmark) for name, values in predictions.items()
        },
        "paired": paired_score(documents, facts, structured, literal, benchmark),
        "by_source_field": by_field,
        "semantic_audit": {
            "status": "pending_actual_source_review",
            "documents": len(full_documents),
            "non_null_predictions": sum(v is not None for v in full.values()),
            "non_null_predictions_in_excluded_documents": sum(
                v is not None and key[0] in excluded for key, v in full.items()
            ),
        },
        "literal_equals_supplemented": True,
        "clinical_accuracy_validated": False,
        "human_workload_estimated": False,
        "correct_empty_is_recovered_information": False,
    }
    return public, private


def run(
    n1_path: Path,
    expected_sha256: str,
    packet_path: Path,
    reference_path: Path,
    specification_path: Path,
    private_out: Path,
) -> Record:
    n1 = json.loads(read_pinned_bytes(n1_path, expected_sha256))
    if n1["status"] != "N1_frozen" or set(n1["implementation_sha256"]) != set(IMPLEMENTATION):
        raise ValueError("unfrozen or incomplete implementation")
    for relative, digest in n1["implementation_sha256"].items():
        if sha(ROOT / relative) != digest:
            raise ValueError("implementation changed")
    raw = {
        name: read_pinned_bytes(path, n1["inputs_sha256"][name])
        for name, path in {
            "packet": packet_path,
            "reference": reference_path,
            "specification": specification_path,
        }.items()
    }
    started_at = datetime.now(UTC).isoformat()
    started = perf_counter()
    public, private = compare(
        json.loads(raw["packet"]),
        json.loads(raw["reference"]),
        json.loads(raw["specification"]),
    )
    private_raw = encode(private)
    write_private_outputs(private_out, {"predictions.json": private_raw})
    public.update(
        status="executed_pending_semantic_and_disclosure_review",
        n1_sha256=expected_sha256,
        reference_sha256=hashlib.sha256(raw["reference"]).hexdigest(),
        predictions_sha256=hashlib.sha256(private_raw).hexdigest(),
        started_at_utc=started_at,
        completed_at_utc=datetime.now(UTC).isoformat(),
        extraction_elapsed_seconds=perf_counter() - started,
    )
    return public


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("n1", "packet", "reference", "specification", "private-out", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--n1-sha256", required=True)
    args = parser.parse_args()
    destination = args.out.resolve()
    protected = (args.n1, args.packet, args.reference, args.specification)
    if (
        args.out.exists()
        or args.out.is_symlink()
        or destination in {p.resolve() for p in protected}
        or destination.is_relative_to(args.private_out.resolve())
    ):
        raise ValueError("aggregate output must be new and separate from inputs/private outputs")
    result = run(
        args.n1, args.n1_sha256, args.packet, args.reference, args.specification, args.private_out
    )
    with args.out.open("xb") as stream:
        stream.write(encode(result))


if __name__ == "__main__":
    main()
