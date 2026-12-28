#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bounded offline advisory retrieval; never labels, dispatches or changes readiness."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, cast

import dense_retrieval as dense
from work_package_receiving_audit import (
    ACTIVE_STATUSES,
    PACKAGE_STATUSES,
    covers_path,
    literal_reservation,
)

SCHEMA_VERSION = 1
HASH_ENCODING = "canonical-json-utf8-v1"
MAX_JSON_BYTES = 4 * 1024 * 1024
MAX_PACKAGE_BYTES = dense.MAX_PACKAGE_BYTES
MAX_ITEMS = 32
MAX_CANDIDATES = 256
MAX_PAIRS = 512
KINDS = ("label", "precedent", "package")
ITEM_KINDS = ("issue", "pull_request", "workflow_failure")
ORIGINS = ("renovate", "bot", "app", "user", "unknown")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
REVISION_RE = re.compile(r"[0-9a-f]{40}")
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/#-]{0,127}")
LABEL_RE = re.compile(r"(?:area|topic|track|kind):[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
WP_RE = re.compile(r"\bWP-[A-Z0-9]+(?:-[A-Z0-9]+)+\b")
TRACK_RE = re.compile(r"(?<![A-Za-z0-9])(?:T|V|A)\d{2}(?![A-Za-z0-9])")
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOP_WORDS = frozenset(
    "a an and are as at be by can for from has have in is it of on or that the this to with".split()
)
ITEM_FIELDS = frozenset(
    (
        "id",
        "kind",
        "title",
        "current_text",
        "actor_login",
        "actor_type",
        "via_app",
        "paths",
        "references",
        "source",
    )
)
RULE_ORDER = ("explicit_package_id", "explicit_reference", "path", "track")
SOURCE_URL_RE = re.compile(
    r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/"
    r"(?:issues|pull|actions/runs)/[1-9][0-9]*(?:#[A-Za-z0-9_-]+)?"
)


def canonical_bytes(value: object) -> bytes:
    """Canonical identity is JSON-content identity, not an original file-byte hash."""
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("Value is not finite UTF-8 JSON") from exc


def json_sha256(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def request_digest(request: dict[str, Any]) -> str:
    return json_sha256({key: value for key, value in request.items() if key != "request_sha256"})


def _object(value: object, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a JSON object")
    if any(not isinstance(key, str) for key in cast(dict[object, Any], value)):
        raise ValueError(f"{name} must have string keys")
    return cast(dict[str, Any], value)


def _version(value: object, name: str) -> dict[str, Any]:
    result = _object(value, name)
    if type(result.get("schema_version")) is not int or result["schema_version"] != SCHEMA_VERSION:
        raise ValueError(f"{name} schema_version must be 1")
    if len(canonical_bytes(result)) > MAX_JSON_BYTES:
        raise ValueError(f"{name} exceeds the JSON byte bound")
    return result


def _text(value: object, name: str, limit: int = 256) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\x00" in value:
        raise ValueError(f"{name} must be nonempty bounded text")
    return value


def _identifier(value: object, name: str) -> str:
    text = _text(value, name, 128)
    if ID_RE.fullmatch(text) is None:
        raise ValueError(f"{name} is not a supported identifier")
    return text


def _list(value: object, name: str, limit: int) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{name} must be a bounded list")
    result = cast(list[Any], value)
    if len(result) > limit:
        raise ValueError(f"{name} must be a bounded list")
    return result


def _strings(value: object, name: str, limit: int = 64, text_limit: int = 512) -> list[str]:
    result = [_text(item, name, text_limit) for item in _list(value, name, limit)]
    if len(set(result)) != len(result):
        raise ValueError(f"{name} contains duplicate entries")
    return result


def _paths(value: object, name: str, limit: int = 64) -> list[str]:
    paths = _strings(value, name, limit)
    for path in paths:
        if (
            path.startswith("/")
            or "\\" in path
            or ":" in path
            or any(part in {".", "..", ""} for part in path.rstrip("/").split("/"))
            or any(ord(char) < 32 for char in path)
        ):
            raise ValueError(f"{name} must contain relative POSIX paths")
    return paths


def _labels(value: object) -> list[str]:
    labels = _strings(value, "labels", 16, 80)
    if any(
        label not in {"dependencies", "github_actions"} and not LABEL_RE.fullmatch(label)
        for label in labels
    ):
        raise ValueError("Only descriptive catalogue labels are supported")
    return labels


def _number(value: object, name: str) -> float:
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(cast(int | float, value))
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _source(value: object) -> dict[str, str] | None:
    """Retain bounded GitHub observation metadata; do not assert verification."""
    if value is None:
        return None
    source = _object(value, "source")
    if set(source) - {"url", "observed_at", "updated_at"}:
        raise ValueError("Unknown source metadata field")
    url = _text(source.get("url"), "source.url", 512)
    if SOURCE_URL_RE.fullmatch(url) is None:
        raise ValueError("Source URL must identify a GitHub issue, PR or workflow run")
    result = {"url": url}
    stamps: dict[str, datetime] = {}
    for key in ("observed_at", "updated_at"):
        if key == "updated_at" and key not in source:
            continue
        raw = _text(source.get(key), f"source.{key}", 64)
        normalized = raw.removesuffix("Z") + "+00:00" if raw.endswith("Z") else raw
        stamp = datetime.fromisoformat(normalized)
        if stamp.tzinfo is None:
            raise ValueError("Source timestamps must include a timezone")
        result[key] = raw
        stamps[key] = stamp
    if "updated_at" in stamps and stamps["updated_at"] > stamps["observed_at"]:
        raise ValueError("Source update cannot be later than its observation")
    return result


def _candidate(value: object, *, package: bool = False) -> dict[str, Any]:
    record = _object(value, "candidate")
    kind = record.get("kind")
    if kind not in (KINDS if package else KINDS[:2]):
        raise ValueError("Unsupported candidate kind")
    candidate: dict[str, Any] = {
        "id": _identifier(record.get("id"), "candidate.id"),
        "kind": kind,
        "title": _text(record.get("title"), "candidate.title", 500),
        "text": _text(record.get("text"), "candidate.text", dense.ADVISORY_TEXT),
        "labels": _labels(record.get("labels", [])),
        "paths": _paths(record.get("paths", []), "candidate.paths", 512),
        "references": _strings(record.get("references", []), "candidate.references", 128),
    }
    if kind == "package":
        candidate["package_status"] = _text(
            record.get("package_status", "unknown"), "package_status", 32
        )
    return candidate


def _unique(records: list[dict[str, Any]], name: str) -> None:
    ids = [record["id"] for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate {name} identifiers")


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(_token: str) -> object:
    raise ValueError("Non-finite JSON constant")


def _read_bytes(path: Path, limit: int) -> bytes:
    if any(part.is_symlink() for part in (path, *path.parents)) or not path.is_file():
        raise ValueError("JSON input must be a regular nonsymlink file")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON input exceeds the byte bound")
    return raw


def _parse_json(raw: bytes) -> dict[str, Any]:
    value: object = json.loads(
        raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys, parse_constant=_reject_constant
    )
    return _object(value, "JSON input")


def load_json(path: Path, *, limit: int = MAX_JSON_BYTES) -> dict[str, Any]:
    """Read a regular, bounded, nonsymlink JSON file with unique object keys."""
    return _parse_json(_read_bytes(path, limit))


def _packages(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    directory = root / "conductor" / "work-packages"
    if not directory.is_dir() or any(part.is_symlink() for part in (directory, *directory.parents)):
        raise ValueError("A nonsymlink Conductor package directory is required")
    paths = sorted(directory.glob("*.json"))
    if len(paths) > MAX_CANDIDATES:
        raise ValueError("Too many Conductor package records")
    candidates: list[dict[str, Any]] = []
    sources: list[dict[str, str]] = []
    total_bytes = 0
    for path in paths:
        raw = _read_bytes(path, MAX_PACKAGE_BYTES)
        total_bytes += len(raw)
        if total_bytes > MAX_JSON_BYTES:
            raise ValueError("Conductor package bytes exceed the total bound")
        record = _parse_json(raw)
        package_id = _identifier(record.get("id"), "package.id")
        status = _text(record.get("status", "unknown"), "package.status", 32)
        if status not in PACKAGE_STATUSES:
            raise ValueError("Invalid package status")
        objective = _text(record.get("objective"), "package.objective", 8000)
        acceptance = _strings(record.get("acceptance", []), "package.acceptance", 64, 8000)
        milestones = _strings(record.get("milestones", []), "package.milestones", 64)
        owned_paths: list[str] = []
        for raw_writer in _list(record.get("writers", []), "package.writers", 64):
            writer = _object(raw_writer, "package.writer")
            paths = _paths(writer.get("paths", []), "package.paths", 512)
            if not all(map(literal_reservation, paths)):
                raise ValueError("Expected literal package paths")
            owned_paths.extend(paths)
        text, view = dense.advisory_package_text(objective, acceptance)
        candidate = _candidate(
            {
                "id": f"package:{package_id}",
                "kind": "package",
                "title": package_id,
                "text": text,
                "paths": sorted(set(owned_paths)) if status in ACTIVE_STATUSES else [],
                "references": [package_id, *milestones],
                "package_status": status,
            },
            package=True,
        )
        if view:
            candidate["advisory_view"] = view
        candidates.append(candidate)
        sources.append(
            {
                "path": path.relative_to(root).as_posix(),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "candidate_id": candidate["id"],
            }
        )
    return candidates, sources


def _tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower())) - STOP_WORDS


def _path_matches(path: str, pattern: str) -> bool:
    if any(char in pattern for char in "*?["):
        return fnmatchcase(path, pattern)
    return covers_path(pattern, path)


def _match_reasons(item: dict[str, Any], candidate: dict[str, Any], query: str) -> list[str]:
    reasons: list[str] = []
    explicit = set(WP_RE.findall(query))
    references = set(cast(list[str], item.get("references", [])))
    candidate_refs = set(cast(list[str], candidate["references"]))
    if explicit & candidate_refs:
        reasons.append("explicit_package_id")
    if references & candidate_refs:
        reasons.append("explicit_reference")
    if any(
        _path_matches(path, pattern)
        for path in item.get("paths", [])
        for pattern in candidate["paths"]
    ):
        reasons.append("path")
    tracks = set(TRACK_RE.findall(query + "\n" + "\n".join(references)))
    if tracks & set(TRACK_RE.findall("\n".join(candidate_refs))):
        reasons.append("track")
    return reasons


def _rule_priority(candidate: dict[str, Any]) -> int:
    return min((RULE_ORDER.index(reason) for reason in candidate["rule_matches"]), default=4)


def _request_rules(value: object) -> dict[str, Any]:
    """Validate bounded rule metadata; content hashes do not authenticate its source."""
    rules = _object(value, "request.item.rules")
    if set(rules) - {
        "origin",
        "origin_basis",
        "actor_login",
        "actor_type",
        "via_app",
        "skip_model",
        "skip_reason",
        "descriptive_labels",
        "matches",
    }:
        raise ValueError("Unknown request rule field")
    if rules.get("origin") not in ORIGINS:
        raise ValueError("Unsupported request origin")
    if rules.get("origin_basis") != "supplied_snapshot_metadata":
        raise ValueError("Origin must be attributed to supplied snapshot metadata")
    for key, limit in (
        ("actor_login", 128),
        ("actor_type", 32),
        ("via_app", 128),
        ("skip_reason", 128),
    ):
        if rules.get(key) is not None:
            _text(rules[key], f"request.rules.{key}", limit)
    if type(rules.get("skip_model")) is not bool:
        raise ValueError("skip_model must be a boolean")
    _labels(rules.get("descriptive_labels", []))
    matched_ids: set[str] = set()
    for raw_match in _list(rules.get("matches"), "request.rules.matches", 2 * MAX_CANDIDATES):
        match = _object(raw_match, "request rule match")
        if set(match) - {"candidate_id", "reasons"}:
            raise ValueError("Unknown request rule match field")
        candidate_id = _identifier(match.get("candidate_id"), "rule match candidate_id")
        reasons = _strings(match.get("reasons"), "rule match reasons", len(RULE_ORDER))
        if not reasons or set(reasons) - set(RULE_ORDER):
            raise ValueError("Invalid request rule match reasons")
        if candidate_id in matched_ids:
            raise ValueError("Duplicate request rule match candidate")
        matched_ids.add(candidate_id)
    return rules


def _match_dense_corpus(
    corpus: dict[str, Any],
    candidates: list[dict[str, Any]],
    package_sources: list[dict[str, str]],
) -> None:
    expected = {value["id"]: value for value in candidates}
    documents = dense.validate_corpus(corpus)
    if {value["id"] for value in documents} != set(expected):
        raise ValueError("Dense corpus differs from the full advisory inventory")
    sources = {value["candidate_id"]: value for value in package_sources}
    for document in documents:
        candidate = expected[document["id"]]
        if document["kind"] != candidate["kind"] or document["text"] != candidate["text"]:
            raise ValueError("Dense candidate content differs from the advisory source")
        if candidate["kind"] == "package":
            source = sources[candidate["id"]]
            if (
                document.get("advisory_view") != candidate.get("advisory_view")
                or document.get("source_path") != source["path"]
                or document.get("source_sha256") != source["sha256"]
            ):
                raise ValueError("Dense package source bytes changed during preparation")
        elif document["title"] != candidate["title"]:
            raise ValueError("Dense candidate title differs from the advisory source")


def prepare_dense_inputs(
    snapshot: dict[str, Any], root: Path, catalogue_path: Path
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Project validated development snapshots; no semantic work returns None."""
    path = catalogue_path.absolute()
    raw = _read_bytes(path, MAX_JSON_BYTES)
    catalogue = _parse_json(raw)
    baseline = prepare(snapshot, root, catalogue)
    eligible = {row["id"] for row in baseline["items"] if not row["rules"]["skip_model"]}
    if not eligible or not (baseline["package_sources"] or catalogue["candidates"]):
        return None
    corpus = dense.build_corpus(root, path, advisory=True)
    packages, _ = _packages(root)
    candidates = [_candidate(value) for value in catalogue["candidates"]] + packages
    _match_dense_corpus(corpus, candidates, baseline["package_sources"])
    if any(
        document["source_sha256"] != hashlib.sha256(raw).hexdigest()
        for document in corpus["documents"]
        if document["kind"] != "package"
    ):
        raise ValueError("Dense catalogue source bytes changed during preparation")
    queries = dense.sealed(
        {
            "schema_version": 1,
            "evaluation_scope": dense.ADVISORY_SCOPE,
            "advisory_input_sha256": baseline["input_sha256"],
            "advisory_catalogue_sha256": baseline["catalogue_sha256"],
            "advisory_catalogue_source_sha256": hashlib.sha256(raw).hexdigest(),
            "items": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "current_text": row["current_text"],
                    "relevant_ids": [],
                }
                for row in snapshot["items"]
                if row["id"] in eligible
            ],
        },
        "queries_sha256",
    )
    dense.validate_queries(queries)
    return corpus, queries


def prepare(
    snapshot: dict[str, Any],
    root: Path,
    catalogue: dict[str, Any],
    *,
    top_k: int = 5,
    dense_embeddings: dict[str, Any] | None = None,
    catalogue_path: Path | None = None,
) -> dict[str, Any]:
    """Build a bounded shortlist; supplied provenance is not authentication."""
    snap = _version(snapshot, "snapshot")
    catalog = _version(catalogue, "catalogue")
    if type(top_k) is not int or not 1 <= top_k <= 10:
        raise ValueError("top_k must be an integer from 1 to 10")
    candidates = [
        _candidate(value)
        for value in _list(catalog.get("candidates"), "catalogue.candidates", MAX_CANDIDATES)
    ]
    packages, package_sources = _packages(root)
    candidates.extend(packages)
    _unique(candidates, "candidate")
    retrieval: dict[str, Any] | None = None
    if dense_embeddings is not None:
        if catalogue_path is None or load_json(catalogue_path) != catalog:
            raise ValueError("Dense retrieval requires the exact advisory catalogue file")
        inputs = prepare_dense_inputs(snap, root, catalogue_path)
        if inputs is None:
            raise ValueError("No dense embeddings are needed for this snapshot")
        corpus, queries = inputs
        _match_dense_corpus(corpus, candidates, package_sources)
        retrieval = dense.retrieve(corpus, queries, dense_embeddings, top_k=len(candidates))
    views = {
        package["id"]: package.pop("advisory_view")
        for package in packages
        if "advisory_view" in package
    }
    documents = {
        candidate["id"]: _tokens(candidate["title"] + "\n" + candidate["text"])
        for candidate in candidates
    }
    items: list[dict[str, Any]] = []
    for raw in _list(snap.get("items"), "snapshot.items", MAX_ITEMS):
        item = _object(raw, "item")
        if set(item) - ITEM_FIELDS:
            raise ValueError("Unsupported item fields; supply current_text, not a historical body")
        item_id = _identifier(item.get("id"), "item.id")
        if item.get("kind") not in ITEM_KINDS:
            raise ValueError("Unsupported item kind")
        title = _text(item.get("title"), "item.title", 500)
        current = _text(item.get("current_text"), "item.current_text", 8000)
        paths = _paths(item.get("paths", []), "item.paths")
        references = _strings(item.get("references", []), "item.references")
        source = _source(item.get("source"))
        login = _text(item["actor_login"], "item.actor_login", 128) if "actor_login" in item else ""
        actor_type = (
            _text(item["actor_type"], "item.actor_type", 32) if "actor_type" in item else ""
        )
        app = _text(item["via_app"], "item.via_app", 128) if "via_app" in item else ""
        renovate = login.casefold() == "renovate[bot]" or app.casefold() == "renovate"
        origin = (
            "renovate"
            if renovate
            else "app"
            if app
            else "bot"
            if actor_type == "Bot"
            else ("user" if actor_type == "User" else "unknown")
        )
        query = title + "\n" + current
        query_tokens = _tokens(query)
        ranked: list[dict[str, Any]] = []
        matches: list[dict[str, Any]] = []
        for candidate in candidates:
            reasons = _match_reasons({"paths": paths, "references": references}, candidate, query)
            tokens = documents[candidate["id"]]
            score = (
                len(query_tokens & tokens) / math.sqrt(len(query_tokens) * len(tokens))
                if query_tokens and tokens
                else 0.0
            )
            if reasons:
                matches.append({"candidate_id": candidate["id"], "reasons": reasons})
            if not renovate and (
                retrieval is not None or candidate["kind"] == "label" or reasons or score > 0
            ):
                ranked.append(
                    {**candidate, "lexical_score": round(score, 12), "rule_matches": reasons}
                )
        shortlisted: list[dict[str, Any]] = []
        for kind in KINDS:
            group = [candidate for candidate in ranked if candidate["kind"] == kind]
            if retrieval is not None and group:
                scores = retrieval["complete_scores"][item_id]
                lexical_ids = [
                    value["id"]
                    for value in sorted(
                        group, key=lambda value: (-value["lexical_score"], value["id"])
                    )
                    if value["lexical_score"] > 0
                ]
                dense_ids = sorted(
                    (value["id"] for value in group), key=lambda key: (-scores[key], key)
                )
                fused = dense.reciprocal_rank_fusion(lexical_ids, dense_ids, top_k=len(group))
                positions = {key: index + 1 for index, key in enumerate(fused)}
                for value in group:
                    value["dense_score"] = scores[value["id"]]
                    value["fusion_rank"] = positions[value["id"]]
                group.sort(
                    key=lambda value: (_rule_priority(value), value["fusion_rank"], value["id"])
                )
            else:
                group.sort(
                    key=lambda value: (_rule_priority(value), -value["lexical_score"], value["id"])
                )
            shortlisted.extend(group[:top_k])
        items.append(
            {
                "id": item_id,
                "kind": item["kind"],
                "query": query,
                "source": source,
                "rules": {
                    "origin": origin,
                    "origin_basis": "supplied_snapshot_metadata",
                    "actor_login": login or None,
                    "actor_type": actor_type or None,
                    "via_app": app or None,
                    "skip_model": renovate,
                    "skip_reason": "known_renovate_origin" if renovate else None,
                    "descriptive_labels": ["dependencies"] if renovate else [],
                    "matches": matches,
                },
                "candidates": shortlisted,
            }
        )
    _unique(items, "item")
    pair_count = sum(len(item["candidates"]) for item in items)
    if pair_count > MAX_PAIRS:
        raise ValueError("Candidate shortlist exceeds the model-pair bound")
    request: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "hash_encoding": HASH_ENCODING,
        "input_sha256": json_sha256(snap),
        "catalogue_sha256": json_sha256(catalog),
        "packages_sha256": json_sha256(package_sources),
        "package_sources": package_sources,
        **({"package_views": views} if views else {}),
        "advisory_only": True,
        "input_scope": "caller_supplied_current_text",
        "top_k": top_k,
        "pair_count": pair_count,
        "items": items,
    }
    if retrieval is not None:
        request["dense_retrieval"] = {
            **{
                key: retrieval[key]
                for key in (
                    "corpus_sha256",
                    "queries_sha256",
                    "embedding_receipt_sha256",
                    "report_sha256",
                    "embedding_spec",
                    "evaluation_scope",
                )
            },
            "method": "rules_then_per_kind_rrf",
            "document_count": len(candidates),
            "query_ids": sorted(row["id"] for row in retrieval["items"]),
            "independent_quality_qualified": False,
            "numerical_reference_qualified": False,
            "label_writing_qualified": False,
        }
    request["request_sha256"] = request_digest(request)
    return validate_request(request)


def validate_request(request: object) -> dict[str, Any]:
    """Validate a model request without any file, network or model execution."""
    result = _version(request, "request")
    if result.get("advisory_only") is not True or result.get("hash_encoding") != HASH_ENCODING:
        raise ValueError("Request must retain its advisory identity and hash encoding")
    if result.get("input_scope") != "caller_supplied_current_text":
        raise ValueError("Request must identify the supplied current-text scope")
    top_k = result.get("top_k")
    if type(top_k) is not int or not 1 <= top_k <= 10:
        raise ValueError("Request top_k is outside the bounded range")
    for key in ("input_sha256", "catalogue_sha256", "packages_sha256", "request_sha256"):
        if not isinstance(result.get(key), str) or SHA256_RE.fullmatch(result[key]) is None:
            raise ValueError(f"Invalid request {key}")
    if result["request_sha256"] != request_digest(result):
        raise ValueError("Request SHA-256 mismatch")
    sources = _list(result.get("package_sources"), "package_sources", MAX_CANDIDATES)
    if result["packages_sha256"] != json_sha256(sources):
        raise ValueError("Package source identity mismatch")
    retrieval: dict[str, Any] | None = None
    if "dense_retrieval" in result:
        retrieval = _object(result["dense_retrieval"], "dense retrieval")
        if (
            retrieval.get("method") != "rules_then_per_kind_rrf"
            or retrieval.get("evaluation_scope") != dense.ADVISORY_SCOPE
            or any(
                retrieval.get(key) is not False
                for key in (
                    "independent_quality_qualified",
                    "numerical_reference_qualified",
                    "label_writing_qualified",
                )
            )
        ):
            raise ValueError("Dense selection must retain its unqualified development scope")
        for key in (
            "corpus_sha256",
            "queries_sha256",
            "embedding_receipt_sha256",
            "report_sha256",
        ):
            if (
                not isinstance(retrieval.get(key), str)
                or SHA256_RE.fullmatch(retrieval[key]) is None
            ):
                raise ValueError("Invalid dense retrieval identity")
        count = retrieval.get("document_count")
        spec = _object(retrieval.get("embedding_spec"), "embedding specification")
        dimensions = spec.get("dimensions")
        if (
            type(count) is not int
            or not 1 <= count <= dense.MAX_DOCUMENTS
            or type(dimensions) is not int
            or not 1 <= dimensions <= dense.MAX_DIMENSIONS
        ):
            raise ValueError("Invalid dense document or dimension bound")
    source_ids: set[str] = set()
    source_paths: set[str] = set()
    for raw_source in sources:
        source = _object(raw_source, "package source")
        source_id = _identifier(source.get("candidate_id"), "package source candidate_id")
        path = _paths([source.get("path")], "package source path")[0]
        digest = source.get("sha256")
        if not isinstance(digest, str) or SHA256_RE.fullmatch(digest) is None:
            raise ValueError("Invalid package source SHA-256")
        if source_id in source_ids or path in source_paths:
            raise ValueError("Duplicate package source")
        source_ids.add(source_id)
        source_paths.add(path)
    if "package_views" in result:
        views = _object(result["package_views"], "package views")
        if not views or not set(views) <= source_ids:
            raise ValueError("Advisory views require bound package sources")
        for view in views.values():
            dense.validate_package_view(view)
    items: list[dict[str, Any]] = []
    count = 0
    for raw in _list(result.get("items"), "request.items", MAX_ITEMS):
        item = _object(raw, "request.item")
        _identifier(item.get("id"), "request.item.id")
        if item.get("kind") not in ITEM_KINDS:
            raise ValueError("Unsupported request item kind")
        _text(item.get("query"), "request.item.query", 8501)
        _source(item.get("source"))
        rules = _request_rules(item.get("rules"))
        values: list[dict[str, Any]] = []
        for raw_candidate in _list(item.get("candidates"), "request.candidates", 30):
            candidate = _object(raw_candidate, "request.candidate")
            _candidate(candidate, package=True)
            if candidate["kind"] == "package" and candidate["id"] not in source_ids:
                raise ValueError("Package candidate has no bound package source")
            score = _number(candidate.get("lexical_score"), "lexical_score")
            if not 0 <= score <= 1:
                raise ValueError("Lexical score is outside its cosine range")
            if retrieval is not None:
                dense_score = _number(candidate.get("dense_score"), "dense score")
                rank = candidate.get("fusion_rank")
                if (
                    not -1 <= dense_score <= 1
                    or type(rank) is not int
                    or not 1 <= rank <= retrieval["document_count"]
                ):
                    raise ValueError("Invalid dense candidate score or rank")
            elif "dense_score" in candidate or "fusion_rank" in candidate:
                raise ValueError("Dense candidate has no retrieval identity")
            reasons = _strings(candidate.get("rule_matches"), "rule_matches", 4)
            if set(reasons) - set(RULE_ORDER):
                raise ValueError("Unknown rule match")
            values.append(candidate)
        _unique(values, "shortlisted candidate")
        if any(sum(value["kind"] == kind for value in values) > top_k for kind in KINDS):
            raise ValueError("Candidate kind exceeds the top_k bound")
        if rules["skip_model"] and values:
            raise ValueError("A deterministic-only item cannot contain model pairs")
        count += len(values)
        items.append(item)
    _unique(items, "request item")
    if retrieval is not None:
        query_ids = _strings(retrieval.get("query_ids"), "dense query IDs", MAX_ITEMS, 128)
        expected_ids = sorted(item["id"] for item in items if not item["rules"]["skip_model"])
        if not expected_ids or query_ids != expected_ids:
            raise ValueError("Dense query coverage differs from the advisory snapshot")
    if (
        type(result.get("pair_count")) is not int
        or result["pair_count"] != count
        or count > MAX_PAIRS
    ):
        raise ValueError("Request pair count does not match its bounded candidates")
    return result


def finish(request: dict[str, Any], score_receipt: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bind complete optional model scores; always abstain from decisions and writes."""
    req = validate_request(request)
    expected = {
        (item["id"], candidate["id"]) for item in req["items"] for candidate in item["candidates"]
    }
    scores: dict[tuple[str, str], float] = {}
    model: dict[str, Any] | None = None
    if score_receipt is not None:
        receipt = _version(score_receipt, "score receipt")
        if receipt.get("request_sha256") != req["request_sha256"]:
            raise ValueError("Score receipt belongs to another request")
        model_id = _text(receipt.get("model_id"), "model_id", 256)
        revision = _text(receipt.get("model_revision"), "model_revision", 40)
        if REVISION_RE.fullmatch(revision) is None:
            raise ValueError("Model revision must be an immutable 40-character SHA")
        backend = _text(receipt.get("backend"), "backend", 128)
        metadata = _object(receipt.get("metadata", {}), "score metadata")
        for raw in _list(receipt.get("scores"), "scores", MAX_PAIRS):
            row = _object(raw, "score")
            key = (
                _identifier(row.get("item_id"), "score.item_id"),
                _identifier(row.get("candidate_id"), "score.candidate_id"),
            )
            if key not in expected or key in scores:
                raise ValueError("Unknown or duplicate model-score pair")
            scores[key] = _number(row.get("score"), "model score")
        if set(scores) != expected:
            raise ValueError("Model scores must cover every shortlisted pair exactly once")
        model = {
            "model_id": model_id,
            "model_revision": revision,
            "backend": backend,
            "receipt_sha256": json_sha256(receipt),
            "metadata": metadata,
        }
    items: list[dict[str, Any]] = []
    for item in req["items"]:
        rankings: dict[str, Any] = {}
        for kind in KINDS:
            candidates = [value for value in item["candidates"] if value["kind"] == kind]
            group: dict[str, Any] = {}
            for method in ("lexical", "model"):
                selected = candidates if method == "lexical" or model is not None else []
                rows: list[dict[str, Any]] = [
                    {
                        "candidate_id": value["id"],
                        "title": value["title"],
                        "labels": value.get("labels", []),
                        "paths": value.get("paths", []),
                        "references": value.get("references", []),
                        "package_source": next(
                            (
                                source
                                for source in req["package_sources"]
                                if source["candidate_id"] == value["id"]
                            ),
                            None,
                        ),
                        "package_status": value.get("package_status"),
                        "rule_matches": value["rule_matches"],
                        **(
                            {
                                "dense_score": value["dense_score"],
                                "fusion_rank": value["fusion_rank"],
                            }
                            if "dense_retrieval" in req
                            else {}
                        ),
                        "score": value["lexical_score"]
                        if method == "lexical"
                        else scores[(item["id"], value["id"])],
                    }
                    for value in selected
                ]
                rows.sort(
                    key=lambda value: (
                        _rule_priority(value),
                        -value["score"],
                        value["candidate_id"],
                    )
                )
                group[method] = rows
            rankings[kind] = group
        items.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "source": item.get("source"),
                "rules": item["rules"],
                "rankings": rankings,
                "no_action": True,
                "abstain": True,
                "abstention_reason": "deterministic_route_only"
                if item["rules"]["skip_model"]
                else (
                    "no_retrieved_candidates"
                    if not item["candidates"]
                    else "no_calibrated_decision_policy"
                ),
            }
        )
    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "request_sha256": req["request_sha256"],
        "input_sha256": req["input_sha256"],
        "catalogue_sha256": req["catalogue_sha256"],
        "packages_sha256": req["packages_sha256"],
        "advisory_only": True,
        "writes_performed": False,
        "no_action": True,
        "promotes_readiness": False,
        "closes_issues": False,
        "scores_are_probabilities": False,
        "calibration_status": "not_evaluated",
        "model": model,
        "items": items,
    }
    if "package_views" in req:
        result["package_views"] = req["package_views"]
    if "dense_retrieval" in req:
        result["dense_retrieval"] = req["dense_retrieval"]
    return result


def _contract_assertions(item: dict[str, Any], raw: object) -> list[dict[str, Any]]:
    expected = _object(raw, "rules expectation")
    if set(expected) - {"origin", "skip_model", "no_action", "abstain", "required_matches"}:
        raise ValueError("Unknown rules expectation field")
    assertions: list[dict[str, Any]] = []
    rules = _object(item.get("rules"), "report rules")
    for field, wanted in expected.items():
        if field == "required_matches":
            matches = [
                _object(entry, "report rule match")
                for entry in _list(rules.get("matches"), "report rule matches", 512)
            ]
            for raw_match in _list(wanted, "required_matches", 16):
                match = _object(raw_match, "required match")
                candidate_id = _identifier(match.get("candidate_id"), "required candidate_id")
                reasons = _strings(match.get("reasons"), "required reasons", 4)
                if not reasons or set(reasons) - set(RULE_ORDER):
                    raise ValueError("Invalid required match reasons")
                actual_reasons = _strings(
                    next(
                        (
                            entry["reasons"]
                            for entry in matches
                            if entry["candidate_id"] == candidate_id
                        ),
                        cast(list[str], []),
                    ),
                    "observed rule reasons",
                    4,
                )
                assertions.append(
                    {
                        "item_id": item["id"],
                        "field": "required_match",
                        "candidate_id": candidate_id,
                        "expected": reasons,
                        "actual": actual_reasons,
                        "passed": set(reasons) <= set(actual_reasons),
                    }
                )
        else:
            if field == "origin":
                if not isinstance(wanted, str) or wanted not in ORIGINS:
                    raise ValueError("Invalid expected origin")
            elif type(wanted) is not bool:
                raise ValueError("Expected contract flags must be boolean")
            actual = item.get(field) if field in {"no_action", "abstain"} else rules.get(field)
            passed = (
                wanted == actual if field == "origin" else type(actual) is bool and wanted is actual
            )
            assertions.append(
                {
                    "item_id": item["id"],
                    "field": field,
                    "expected": wanted,
                    "actual": actual,
                    "passed": passed,
                }
            )
    return assertions


def evaluate(report: dict[str, Any], expectations: dict[str, Any]) -> dict[str, Any]:
    """Count development-fixture retrieval hits; this does not qualify label writes."""
    result = _version(report, "report")
    if result.get("advisory_only") is not True or result.get("no_action") is not True:
        raise ValueError("Evaluation requires an advisory report")
    expected = _object(expectations, "expectations")
    if len(expected) > MAX_ITEMS:
        raise ValueError("Too many evaluation cases")
    items = [
        _object(item, "report.item")
        for item in _list(result.get("items"), "report.items", MAX_ITEMS)
    ]
    for item in items:
        _identifier(item.get("id"), "report.item.id")
    _unique(items, "report item")
    by_id = {item["id"]: item for item in items}
    if set(expected) - set(by_id):
        raise ValueError("Expectation names an unknown report item")
    methods = ("lexical", "model") if result.get("model") is not None else ("lexical",)
    metrics = {
        method: {
            kind: {
                "denominator": 0,
                "top1_hits": 0,
                "top3_hits": 0,
                "negative_cases": 0,
                "empty_negative_rankings": 0,
            }
            for kind in KINDS
        }
        for method in methods
    }
    cases: list[dict[str, Any]] = []
    assertions: list[dict[str, Any]] = []
    for item_id, raw in expected.items():
        target = _object(raw, "expectation")
        if set(target) - {*KINDS, "rules"}:
            raise ValueError("Unknown expectation candidate kind")
        for kind, values in target.items():
            if kind == "rules":
                assertions.extend(_contract_assertions(by_id[item_id], values))
                continue
            relevant = _strings(values, "relevant candidate IDs", 64, 128)
            rankings = _object(by_id[item_id].get("rankings"), "report rankings")
            group = _object(rankings.get(kind), "report ranking kind")
            for method in methods:
                rows = [
                    _object(row, "ranked result")
                    for row in _list(group.get(method), "ranked results", 10)
                ]
                positions: dict[str, int] = {}
                for index, row in enumerate(rows):
                    candidate_id = _identifier(row.get("candidate_id"), "ranked candidate_id")
                    if candidate_id in positions:
                        raise ValueError("Duplicate ranked candidate")
                    positions[candidate_id] = index + 1
                ranks = {candidate_id: positions.get(candidate_id) for candidate_id in relevant}
                present = [rank for rank in ranks.values() if rank is not None]
                hit1 = bool(present and min(present) <= 1)
                hit3 = bool(present and min(present) <= 3)
                metric = metrics[method][kind]
                if relevant:
                    metric["denominator"] += 1
                    metric["top1_hits"] += int(hit1)
                    metric["top3_hits"] += int(hit3)
                else:
                    metric["negative_cases"] += 1
                    metric["empty_negative_rankings"] += int(not rows)
                cases.append(
                    {
                        "item_id": item_id,
                        "kind": kind,
                        "method": method,
                        "relevant_ranks": ranks,
                        "top1_hit": hit1,
                        "top3_hit": hit3,
                        "no_relevant_candidate_expected": not relevant,
                        "ranking_empty": not rows,
                    }
                )
    return {
        "schema_version": SCHEMA_VERSION,
        "report_sha256": json_sha256(result),
        "expectations_sha256": json_sha256(expected),
        "development_fixture_only": True,
        "unqualified_for_label_writes": True,
        "calibration_status": "not_evaluated",
        "metric_definition": "any relevant candidate in top-k; positive cases only",
        "metrics": metrics,
        "cases": cases,
        "contract_checks": {
            "total": len(assertions),
            "passed": sum(entry["passed"] for entry in assertions),
            "failed": sum(not entry["passed"] for entry in assertions),
        },
        "contract_cases": assertions,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--snapshot", type=Path, required=True)
    prepare_parser.add_argument("--catalogue", type=Path, required=True)
    prepare_parser.add_argument("--repo-root", type=Path, required=True)
    prepare_parser.add_argument("--top-k", type=int, default=5)
    prepare_parser.add_argument("--dense-embeddings", type=Path)
    dense_parser = commands.add_parser("dense-inputs")
    dense_parser.add_argument("--snapshot", type=Path, required=True)
    dense_parser.add_argument("--catalogue", type=Path, required=True)
    dense_parser.add_argument("--repo-root", type=Path, required=True)
    dense_parser.add_argument("--corpus-output", type=Path, required=True)
    dense_parser.add_argument("--queries-output", type=Path, required=True)
    finish_parser = commands.add_parser("finish")
    finish_parser.add_argument("--request", type=Path, required=True)
    finish_parser.add_argument("--scores", type=Path)
    evaluation_parser = commands.add_parser("evaluate")
    evaluation_parser.add_argument("--report", type=Path, required=True)
    evaluation_parser.add_argument("--expectations", type=Path, required=True)
    for command in (prepare_parser, finish_parser, evaluation_parser):
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "dense-inputs":
            inputs = prepare_dense_inputs(load_json(args.snapshot), args.repo_root, args.catalogue)
            if inputs is None:
                print(json.dumps({"model_required": False, "reason": "no_semantic_work"}))
                return 0
            targets = [cast(Path, args.corpus_output), cast(Path, args.queries_output)]
            for path in targets:
                if path.exists() or any(part.is_symlink() for part in (path, *path.parents)):
                    raise ValueError("Dense output must be a new nonsymlink path")
            if targets[0].resolve() == targets[1].resolve():
                raise ValueError("Dense output paths must differ")
            for path, value in zip(targets, inputs, strict=True):
                dense.write_json(path, value)
            return 0
        if args.command == "prepare":
            output = prepare(
                load_json(args.snapshot),
                args.repo_root,
                load_json(args.catalogue),
                top_k=args.top_k,
                dense_embeddings=(
                    load_json(args.dense_embeddings, limit=dense.MAX_JSON_BYTES)
                    if args.dense_embeddings
                    else None
                ),
                catalogue_path=args.catalogue,
            )
        elif args.command == "finish":
            output = finish(
                load_json(args.request), load_json(args.scores) if args.scores else None
            )
        else:
            output = evaluate(load_json(args.report), load_json(args.expectations))
        destination = cast(Path, args.output)
        if any(part.is_symlink() for part in (destination, *destination.parents)):
            raise ValueError("Output must not traverse a symlink")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as handle:
            handle.write(
                json.dumps(output, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
                + "\n"
            )
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Advisory triage failed: {error}", file=sys.stderr)
        return 2
    if args.command == "evaluate" and output["contract_checks"]["failed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
