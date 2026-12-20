#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare declared advisory references; never qualify a model or authorize actions."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

import advisory_triage as triage

Record = dict[str, Any]
SPLITS = ("development", "calibration", "held_out")
PROVENANCE_FLAGS = (
    "independent_review_claimed",
    "human_review_claimed",
    "candidate_predictions_seen",
    "baseline_code_seen",
    "implementation_participation",
)
ANNOTATION_METHODS = {"agent_review", "human_review", "mixed_review", "synthetic_control"}
MAX_METHODS = 4


def _object(value: object, name: str, fields: set[str] | None = None) -> Record:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    result = cast(Record, value)
    if any(not isinstance(key, str) for key in cast(dict[object, Any], value)):
        raise ValueError(f"{name} keys must be strings")
    if fields is not None and set(result) != fields:
        raise ValueError(f"{name} fields differ")
    return result


def _array(value: object, name: str, limit: int) -> list[Any]:
    if not isinstance(value, list) or len(cast(list[Any], value)) > limit:
        raise ValueError(f"{name} must be a bounded list")
    return cast(list[Any], value)


def _text(value: object, name: str, limit: int = 128) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\x00" in value:
        raise ValueError(f"Invalid {name}")
    return value


def _identifier(value: object, name: str) -> str:
    text = _text(value, name)
    if triage.ID_RE.fullmatch(text) is None:
        raise ValueError(f"Invalid {name}")
    return text


def _digest(value: object, name: str) -> str:
    text = _text(value, name, 64)
    if triage.SHA256_RE.fullmatch(text) is None:
        raise ValueError(f"Invalid {name}")
    return text


def _version(record: Record) -> None:
    if type(record.get("schema_version")) is not int or record["schema_version"] != 1:
        raise ValueError("schema_version must be 1")


def _time(value: object) -> datetime:
    text = _text(value, "UTC timestamp", 20)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", text) is None:
        raise ValueError("Timestamps must use UTC YYYY-MM-DDTHH:MM:SSZ")
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def case_digest(item: Record) -> str:
    """Bind current query, source and deterministic observations, excluding selection."""
    return triage.json_sha256(
        {key: item.get(key) for key in ("id", "kind", "query", "source", "rules")}
    )


def _texts(value: object, name: str, limit: int, text_limit: int = 512) -> list[str]:
    values = [_text(part, name, text_limit) for part in _array(value, name, limit)]
    if len(set(values)) != len(values):
        raise ValueError(f"Duplicate {name}")
    return values


def _catalogue_payload(candidate: Record) -> None:
    """Apply the existing catalogue bounds also to candidates absent from shortlists."""
    _text(candidate.get("title"), "candidate title", 500)
    _text(candidate.get("text"), "candidate text", 16000)
    labels = _texts(candidate.get("labels", []), "candidate labels", 16, 80)
    if any(
        label not in {"dependencies", "github_actions"} and not triage.LABEL_RE.fullmatch(label)
        for label in labels
    ):
        raise ValueError("Only existing descriptive catalogue labels are supported")
    for path in _texts(candidate.get("paths", []), "candidate paths", 512):
        if (
            path.startswith("/")
            or "\\" in path
            or ":" in path
            or any(part in {".", "..", ""} for part in path.rstrip("/").split("/"))
            or any(ord(char) < 32 for char in path)
        ):
            raise ValueError("Candidate paths must be relative POSIX paths")
    _texts(candidate.get("references", []), "candidate references", 128)


def _source_entity(source: Record) -> str:
    """Normalize aliases of one already validated GitHub issue, PR or workflow run."""
    parts = urlsplit(_text(source["url"], "source URL", 512)).path.strip("/").split("/")
    kind = "issue_or_pr" if parts[2] in {"issues", "pull"} else "workflow_run"
    return "/".join((parts[0].casefold(), parts[1].casefold(), kind, parts[-1]))


def _inventory(value: object) -> tuple[Record, dict[str, str]]:
    inventory = _object(value, "inventory", {"schema_version", "catalogue", "package_sources"})
    _version(inventory)
    catalogue = _object(inventory["catalogue"], "catalogue")
    _version(catalogue)
    known: dict[str, str] = {}
    for raw in _array(catalogue.get("candidates"), "catalogue candidates", triage.MAX_CANDIDATES):
        candidate = _object(raw, "catalogue candidate")
        identifier = _identifier(candidate.get("id"), "candidate id")
        kind = candidate.get("kind")
        if kind not in ("label", "precedent") or identifier in known:
            raise ValueError("Invalid or duplicate catalogue candidate")
        _catalogue_payload(candidate)
        known[identifier] = cast(str, kind)
    paths: set[str] = set()
    for raw in _array(inventory["package_sources"], "package sources", triage.MAX_CANDIDATES):
        source = _object(raw, "package source", {"candidate_id", "path", "sha256"})
        identifier = _identifier(source["candidate_id"], "package id")
        path = _text(source["path"], "package path", 512)
        _digest(source["sha256"], "package source hash")
        if identifier in known or path in paths:
            raise ValueError("Duplicate inventory package")
        known[identifier] = "package"
        paths.add(path)
    return inventory, known


def _methods(
    raw_methods: object, inventory: Record, known: dict[str, str]
) -> tuple[list[Record], list[Record]]:
    values = _array(raw_methods, "methods", MAX_METHODS)
    if not values:
        raise ValueError("At least one comparison method is required")
    methods: list[Record] = []
    anchor: Record | None = None
    identifiers: set[str] = set()
    package_payloads: dict[str, str] = {}
    fixed_evidence: dict[tuple[str, str], tuple[float, tuple[str, ...]]] = {}
    catalogue = {row["id"]: row for row in inventory["catalogue"]["candidates"]}
    for raw in values:
        method = _object(
            raw, "method", {"id", "ordering", "request", "score_receipt", "unavailable_reason"}
        )
        identifier = _identifier(method["id"], "method id")
        if identifier in identifiers or method["ordering"] not in ("lexical", "model"):
            raise ValueError("Duplicate method or unsupported ordering")
        identifiers.add(identifier)
        reason = method["unavailable_reason"]
        if reason is not None:
            _text(reason, "unavailable reason", 512)
        request = method["request"]
        receipt = method["score_receipt"]
        report: Record | None = None
        if request is None:
            if receipt is not None or reason is None:
                raise ValueError("A missing request needs a reason and no receipt")
        else:
            request = triage.validate_request(request)
            if (
                request["catalogue_sha256"] != triage.json_sha256(inventory["catalogue"])
                or request["package_sources"] != inventory["package_sources"]
            ):
                raise ValueError("Request inventory differs")
            if anchor is None:
                anchor = request
            elif (
                request["input_sha256"] != anchor["input_sha256"]
                or {row["id"]: case_digest(row) for row in request["items"]}
                != {row["id"]: case_digest(row) for row in anchor["items"]}
            ):
                raise ValueError("Methods must cover the same exact current cases")
            for row in request["items"]:
                matches = {
                    match["candidate_id"]: set(match["reasons"])
                    for match in row["rules"]["matches"]
                }
                for candidate in row["candidates"]:
                    if set(candidate["rule_matches"]) != matches.get(candidate["id"], set()):
                        raise ValueError("Candidate rule evidence differs from the bound case")
                    key = (row["id"], candidate["id"])
                    witness: tuple[float, tuple[str, ...]] = (
                        float(candidate["lexical_score"]),
                        tuple(sorted(candidate["rule_matches"])),
                    )
                    if fixed_evidence.setdefault(key, witness) != witness:
                        raise ValueError("Compared deterministic candidate evidence differs")
                    if known.get(candidate["id"]) != candidate["kind"]:
                        raise ValueError("Shortlisted candidate is outside the full inventory")
                    if candidate["kind"] != "package":
                        original = catalogue[candidate["id"]]
                        if any(
                            candidate.get(key, []) != original.get(key, [])
                            for key in ("title", "text", "labels", "paths", "references")
                        ):
                            raise ValueError("Shortlisted catalogue content differs")
                    else:
                        payload = triage.json_sha256(
                            {
                                key: candidate.get(
                                    key, "unknown" if key == "package_status" else []
                                )
                                for key in (
                                    "title",
                                    "text",
                                    "labels",
                                    "paths",
                                    "references",
                                    "package_status",
                                )
                            }
                        )
                        if package_payloads.setdefault(candidate["id"], payload) != payload:
                            raise ValueError("Compared package candidate payloads differ")
            if method["ordering"] == "lexical" and receipt is not None:
                raise ValueError("A lexical method must not consume a model receipt")
            missing_scores = (
                method["ordering"] == "model" and receipt is None and request["pair_count"] > 0
            )
            if missing_scores != (reason is not None):
                raise ValueError("Missing model scores need a reason; available methods do not")
            checked = None if receipt is None else _object(receipt, "score receipt")
            report = triage.finish(request, checked)
        methods.append({**method, "request": request, "report": report})
    if anchor is None:
        raise ValueError("One validated request is required to establish the cohort")
    return methods, cast(list[Record], anchor["items"])


def _reference(
    value: object, inventory: Record, methods: list[Record], items: list[Record]
) -> tuple[Record, list[Record]]:
    reference = _object(
        value,
        "reference",
        {
            "schema_version",
            "scope",
            "input_sha256",
            "inventory_sha256",
            "protocol_sha256",
            "frozen_at",
            "temporal_cutoffs",
            "provenance",
            "records",
        },
    )
    _version(reference)
    if reference["scope"] != "advisory_snapshot_reference":
        raise ValueError("Unsupported reference scope")
    _digest(reference["protocol_sha256"], "protocol hash")
    if reference["inventory_sha256"] != triage.json_sha256(inventory):
        raise ValueError("Reference inventory identity differs")
    requests = [method["request"] for method in methods if method["request"] is not None]
    if reference["input_sha256"] != requests[0]["input_sha256"]:
        raise ValueError("Reference input identity differs")
    frozen = _time(reference["frozen_at"])
    cutoffs = _object(
        reference["temporal_cutoffs"], "temporal cutoffs", {"development_end", "calibration_end"}
    )
    development, calibration = _time(cutoffs["development_end"]), _time(cutoffs["calibration_end"])
    if not development < calibration <= frozen:
        raise ValueError("Temporal cutoffs are not ordered")
    provenance = _object(
        reference["provenance"], "provenance", {"annotation_method", *PROVENANCE_FLAGS}
    )
    if (
        not isinstance(provenance["annotation_method"], str)
        or provenance["annotation_method"] not in ANNOTATION_METHODS
        or any(type(provenance[key]) is not bool for key in PROVENANCE_FLAGS)
    ):
        raise ValueError("Invalid declared annotation provenance")
    by_id = {item["id"]: item for item in items}
    records: list[Record] = []
    seen: set[str] = set()
    families: dict[str, str] = {}
    entities: dict[str, str] = {}
    for raw in _array(reference["records"], "reference records", triage.MAX_ITEMS):
        record = _object(
            raw, "reference record", {"item_id", "case_sha256", "family_id", "split", "judgments"}
        )
        identifier = _identifier(record["item_id"], "reference item id")
        if identifier not in by_id or identifier in seen:
            raise ValueError("Unknown or duplicate reference case")
        seen.add(identifier)
        item = by_id[identifier]
        if record["case_sha256"] != case_digest(item):
            raise ValueError("Reference current case identity differs")
        source = _object(item.get("source"), "case source")
        updated, observed = _time(source.get("updated_at")), _time(source.get("observed_at"))
        if not updated <= observed <= frozen:
            raise ValueError("Case update/observation is later than the declared freeze")
        split = (
            "development"
            if updated <= development
            else "calibration"
            if updated <= calibration
            else "held_out"
        )
        family = _identifier(record["family_id"], "family id")
        if record["split"] != split or families.setdefault(family, split) != split:
            raise ValueError("Incorrect temporal partition or a family crosses partitions")
        if entities.setdefault(_source_entity(source), family) != family:
            raise ValueError("One source entity must retain one declared family")
        if split == "held_out" and provenance["candidate_predictions_seen"]:
            raise ValueError("Prediction-exposed cases cannot be declared held out")
        records.append(record)
    if seen != set(by_id):
        raise ValueError("Reference must account for every case exactly once")
    return reference, records


def _judgments(records: list[Record], known: dict[str, str]) -> None:
    for record in records:
        judgments = _object(record["judgments"], "judgments", set(triage.KINDS))
        for kind in triage.KINDS:
            judgment = _object(judgments[kind], "judgment", {"status", "relevant_ids"})
            relevant = [
                _identifier(value, "relevant id")
                for value in _array(judgment["relevant_ids"], "relevant ids", len(known))
            ]
            status = judgment["status"]
            if (
                status not in ("positive", "none", "unresolved")
                or (status == "positive") != bool(relevant)
                or len(set(relevant)) != len(relevant)
                or any(known.get(identifier) != kind for identifier in relevant)
            ):
                raise ValueError("Invalid relevance judgment")


def _case_result(record: Record, item: Record, methods: list[Record], top_k: int) -> Record:
    result: Record = {
        "item_id": record["item_id"],
        "case_sha256": record["case_sha256"],
        "family_id": record["family_id"],
        "split": record["split"],
        "source": item["source"],
        "judgments": record["judgments"],
        "methods": {},
    }
    for method in methods:
        request, report = method["request"], method["report"]
        selected = (
            next((row for row in request["items"] if row["id"] == item["id"]), None)
            if request is not None
            else None
        )
        output = (
            next((row for row in report["items"] if row["id"] == item["id"]), None)
            if report is not None
            else None
        )
        groups: Record = {}
        for kind in triage.KINDS:
            shortlist: list[str] | None = None
            ranking: list[str] | None = None
            status = "missing_request"
            if selected is not None and output is not None:
                shortlist = [
                    candidate["id"]
                    for candidate in selected["candidates"]
                    if candidate["kind"] == kind
                ]
                if selected["rules"]["skip_model"]:
                    status = "deterministic_only"
                elif not shortlist:
                    status = "empty_shortlist"
                elif method["ordering"] == "model" and method["score_receipt"] is None:
                    status = "missing_scores"
                else:
                    status = "available"
                if status != "missing_scores":
                    ranking = [
                        row["candidate_id"] for row in output["rankings"][kind][method["ordering"]]
                    ]
            relevant = set(record["judgments"][kind]["relevant_ids"])
            positive = record["judgments"][kind]["status"] == "positive"
            judged = record["judgments"][kind]["status"] != "unresolved"
            ranks = (
                {
                    identifier: ranking.index(identifier) + 1 if identifier in ranking else None
                    for identifier in sorted(relevant)
                }
                if ranking is not None
                else None
            )
            reciprocal = (
                next((1.0 / rank for rank, key in enumerate(ranking, 1) if key in relevant), 0.0)
                if positive and ranking is not None
                else None
            )
            groups[kind] = {
                "status": status,
                "shortlist": shortlist,
                "ranking": ranking,
                "relevant_ranks": ranks,
                "shortlist_recall": (
                    len(set(shortlist) & relevant) / len(relevant)
                    if positive and shortlist is not None
                    else None
                ),
                "recall_at_k": (
                    len(set(ranking[:top_k]) & relevant) / len(relevant)
                    if positive and ranking is not None
                    else None
                ),
                "reciprocal_rank": reciprocal,
                "hit_at_1": (
                    bool(ranking and ranking[0] in relevant)
                    if positive and ranking is not None
                    else None
                ),
                "hit_at_k": (
                    bool(set(ranking[:top_k]) & relevant)
                    if positive and ranking is not None
                    else None
                ),
                "false_suggestions_at_k": (
                    len(set(ranking[:top_k]) - relevant) if judged and ranking is not None else None
                ),
            }
        result["methods"][method["id"]] = groups
    return result


def _summary(rows: list[Record], method_ids: list[str]) -> Record:
    kinds: Record = {}
    for kind in triage.KINDS:
        positive = [row for row in rows if row["judgments"][kind]["status"] == "positive"]
        negative = [row for row in rows if row["judgments"][kind]["status"] == "none"]
        summaries: Record = {}
        paired: Record = {}
        for identifier in method_ids:
            values: list[Record] = [row["methods"][identifier][kind] for row in rows]
            positives: list[Record] = [row["methods"][identifier][kind] for row in positive]
            negatives: list[Record] = [row["methods"][identifier][kind] for row in negative]
            summaries[identifier] = {
                "available_rankings": sum(value["ranking"] is not None for value in values),
                "missing_rankings": sum(value["ranking"] is None for value in values),
                "missing_shortlists": sum(value["shortlist"] is None for value in values),
                "deterministic_only": sum(
                    value["status"] == "deterministic_only" for value in values
                ),
                "positive_missing_rankings": sum(value["ranking"] is None for value in positives),
                "none_missing_rankings": sum(value["ranking"] is None for value in negatives),
                "none_nonempty_rankings": sum(bool(value["ranking"]) for value in negatives),
                "none_empty_rankings": sum(value["ranking"] == [] for value in negatives),
                "top1_hits": sum(bool(value["hit_at_1"]) for value in positives),
                "topk_hits": sum(bool(value["hit_at_k"]) for value in positives),
                **{
                    output: (
                        math.fsum(value[field] or 0.0 for value in positives) / len(positives)
                        if positives
                        else None
                    )
                    for output, field in (
                        ("mean_shortlist_recall", "shortlist_recall"),
                        ("mean_recall_at_k", "recall_at_k"),
                        ("mrr", "reciprocal_rank"),
                    )
                },
                "false_suggestions_at_k": sum(
                    value["false_suggestions_at_k"] or 0 for value in values
                ),
                "false_suggestions_evaluated_cases": sum(
                    value["false_suggestions_at_k"] is not None for value in values
                ),
            }
            counts = dict.fromkeys(
                ("improved", "regressed", "unchanged", "unresolved", "missing"), 0
            )
            for row in rows:
                status = row["judgments"][kind]["status"]
                before = row["methods"][method_ids[0]][kind]
                after = row["methods"][identifier][kind]
                if status == "unresolved":
                    disposition = "unresolved"
                elif before["ranking"] is None or after["ranking"] is None:
                    disposition = "missing"
                else:
                    old, new = (
                        (before["reciprocal_rank"], after["reciprocal_rank"])
                        if status == "positive"
                        else (int(not before["ranking"]), int(not after["ranking"]))
                    )
                    disposition = (
                        "improved" if new > old else "regressed" if new < old else "unchanged"
                    )
                counts[disposition] += 1
            paired[identifier] = counts
        kinds[kind] = {
            "positive_cases": len(positive),
            "none_cases": len(negative),
            "unresolved_cases": len(rows) - len(positive) - len(negative),
            "methods": summaries,
            "paired": paired,
        }
    return {
        "case_count": len(rows),
        "family_count": len({row["family_id"] for row in rows}),
        "kinds": kinds,
    }


def evaluate(
    reference: Record, inventory: Record, methods: list[Record], *, top_k: int = 3
) -> Record:
    """Describe agreement with supplied judgments; digests do not authenticate provenance."""
    if type(top_k) is not int or not 1 <= top_k <= 10:
        raise ValueError("top_k must be an integer from 1 to 10")
    if len(triage.canonical_bytes([reference, inventory, methods])) > triage.MAX_JSON_BYTES:
        raise ValueError("Comparison inputs exceed the JSON byte bound")
    checked_inventory, known = _inventory(inventory)
    checked_methods, items = _methods(methods, checked_inventory, known)
    checked_reference, records = _reference(reference, checked_inventory, checked_methods, items)
    _judgments(records, known)
    by_id = {item["id"]: item for item in items}
    rows = [
        _case_result(record, by_id[record["item_id"]], checked_methods, top_k) for record in records
    ]
    method_ids = [method["id"] for method in checked_methods]
    result: Record = {
        "schema_version": 1,
        "scope": checked_reference["scope"],
        "reference_sha256": triage.json_sha256(reference),
        "inventory_sha256": triage.json_sha256(inventory),
        "input_sha256": reference["input_sha256"],
        "protocol_sha256": reference["protocol_sha256"],
        "reference_frozen_at": reference["frozen_at"],
        "declared_provenance": reference["provenance"],
        "temporal_cutoffs": reference["temporal_cutoffs"],
        "temporal_basis": "snapshot_updated_at_not_original_triage_time",
        "metric_scope": "agreement_with_declared_relevance_not_verified_ground_truth",
        "missing_metric_policy": "positive_denominators_include_missing_as_zero_observed_hits",
        "paired_criterion": "positive_reciprocal_rank_or_none_empty_ranking",
        "baseline_method": method_ids[0],
        "top_k": top_k,
        "methods": [
            {
                "id": method["id"],
                "ordering": method["ordering"],
                "request_sha256": (
                    method["request"]["request_sha256"] if method["request"] is not None else None
                ),
                "receipt_sha256": (
                    triage.json_sha256(method["score_receipt"])
                    if method["score_receipt"] is not None
                    else None
                ),
                "selection_scope": (
                    method["request"].get("dense_retrieval", {}).get("evaluation_scope", "lexical")
                    if method["request"] is not None
                    else None
                ),
                "unavailable_reason": method["unavailable_reason"],
            }
            for method in checked_methods
        ],
        "overall": _summary(rows, method_ids),
        "by_split": {
            split: _summary([row for row in rows if row["split"] == split], method_ids)
            for split in SPLITS
        },
        "cases": rows,
        "advisory_only": True,
        "no_action": True,
        "writes_performed": False,
        "promotes_readiness": False,
        "closes_issues": False,
        "inventory_binding_scope": "supplied_catalogue_and_package_source_digests",
        "source_authentication_verified": False,
        "reference_freeze_verified": False,
        "independence_verified": False,
        "held_out_performance_verified": False,
        "model_execution_verified": False,
        "resources_evaluated": False,
        "calibration_qualified": False,
        "calibration_status": "not_evaluated",
        "label_activation_authorized": False,
        "label_writing_qualified": False,
        "independent_quality_qualified": False,
        "scientific_acceptance": False,
        "labels_applied": [],
        "qualification_status": "not_established",
    }
    result["evaluation_sha256"] = triage.json_sha256(result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Bounded comparison bundle")
    parser.add_argument("--output", type=Path, required=True, help="New evaluation JSON file")
    args = parser.parse_args(argv)
    source, output = cast(Path, args.input), cast(Path, args.output)
    try:
        if source.resolve() == output.resolve() or any(
            part.is_symlink() for part in (output, *output.parents)
        ):
            raise ValueError("Output must be a separate nonsymlink path")
        bundle = _object(
            triage.load_json(source),
            "comparison bundle",
            {"schema_version", "reference", "inventory", "methods", "top_k"},
        )
        _version(bundle)
        result = evaluate(
            bundle["reference"], bundle["inventory"], bundle["methods"], top_k=bundle["top_k"]
        )
        with output.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Advisory reference evaluation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
