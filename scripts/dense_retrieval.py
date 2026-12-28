#!/usr/bin/env python3
"""Full-corpus retrieval for public development cases; never write labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any, cast
from urllib.parse import quote

from repo_context import MANIFEST_PATH, load_manifest

Record = dict[str, Any]
MAX_JSON_BYTES = 16 * 1024 * 1024
# Match the pinned Conductor engine for individual files and the split registry.
MAX_PACKAGE_BYTES = 1024 * 1024
MAX_DOCUMENTS = 512
MAX_QUERIES = 32
MAX_TEXT = 32000
ADVISORY_TEXT = 16000
MAX_DIMENSIONS = 2048
SCOPE = "development_queries_from_public_packages"
ADVISORY_SCOPE = "development_advisory_snapshots"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/#-]{0,127}")
WP = re.compile(r"\bWP-[A-Z0-9]+(?:-[A-Z0-9]+)+\b", re.IGNORECASE)


def content_digest(value: Record, field: str) -> str:
    payload = {key: item for key, item in value.items() if key != field}
    raw = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def sealed(value: Record, field: str) -> Record:
    return {**value, field: content_digest(value, field)}


def _safe_path(path: Path) -> Path:
    path = path.absolute()
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Symbolic links are not accepted")
    return path


def _read_bytes(path: Path, maximum: int = MAX_JSON_BYTES) -> bytes:
    path = _safe_path(path)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Input must be a regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Input must be a regular file")
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError("Input exceeds byte bound")
    return raw


def _pairs(pairs: list[tuple[str, Any]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _constant(value: str) -> None:
    raise ValueError(f"Nonfinite JSON constant: {value}")


def _decode(raw: bytes) -> Record:
    value: Any = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    result = cast(Record, value)
    json.dumps(result, allow_nan=False)
    return result


def read_json(path: Path | str) -> Record:
    return _decode(_read_bytes(Path(path)))


def _new_output(path: Path) -> Path:
    path = _safe_path(path)
    if path.exists():
        raise ValueError("Output already exists")
    return path


def write_json(path: Path | str, value: Record) -> None:
    raw = (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("Output exceeds byte bound")
    target = _new_output(Path(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    _safe_path(target)
    with target.open("xb") as stream:
        stream.write(raw)


def _text(value: Any, name: str, maximum: int = MAX_TEXT, *, empty: bool = False) -> str:
    if not isinstance(value, str) or len(value) > maximum or (not empty and not value.strip()):
        raise ValueError(f"Invalid {name}")
    return value


def _number(value: Any, maximum: int, name: str) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"Invalid {name}")
    return value


def _ids(value: Any, maximum: int = MAX_DOCUMENTS) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Expected identifier list")
    values = cast(list[Any], value)
    if len(values) > maximum:
        raise ValueError("Too many identifiers")
    result = [_text(item, "identifier", 128) for item in values]
    if any(ID.fullmatch(item) is None for item in result) or len(set(result)) != len(result):
        raise ValueError("Invalid or duplicate identifiers")
    return result


def _rows(value: Record, field: str, maximum: int, *, allow_empty: bool = False) -> list[Record]:
    rows: Any = value.get(field)
    minimum = 0 if allow_empty else 1
    if not isinstance(rows, list) or not minimum <= len(cast(list[Any], rows)) <= maximum:
        raise ValueError(f"Invalid {field} count")
    result: list[Record] = []
    for row in cast(list[Any], rows):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid {field} row")
        result.append(cast(Record, row))
    _ids([row.get("id") for row in result], maximum)
    return result


def _check_seal(value: Record, field: str) -> None:
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise ValueError("Unsupported schema")
    if value.get(field) != content_digest(value, field):
        raise ValueError(f"Invalid {field}")


def validate_corpus(corpus: Record) -> list[Record]:
    _check_seal(corpus, "corpus_sha256")
    documents = _rows(corpus, "documents", MAX_DOCUMENTS)
    for document in documents:
        if document.get("kind") not in ("package", "label", "precedent"):
            raise ValueError("Invalid document kind")
        _text(document.get("title"), "document title", 2048)
        _text(document.get("text"), "document text")
        if "advisory_view" in document:
            if document["kind"] != "package" or len(document["text"]) > ADVISORY_TEXT:
                raise ValueError("Invalid document for advisory view")
            validate_package_view(document["advisory_view"])
    return documents


def validate_queries(queries: Record) -> list[Record]:
    _check_seal(queries, "queries_sha256")
    if queries.get("evaluation_scope") not in (SCOPE, ADVISORY_SCOPE):
        raise ValueError("Only public development queries are supported")
    items = _rows(queries, "items", MAX_QUERIES)
    for item in items:
        _text(item.get("title"), "query title", 2048)
        _text(item.get("current_text"), "query current text", empty=True)
        _ids(item.get("relevant_ids"))
    return items


def _relative(value: Any) -> str:
    name = _text(value, "repository relative path", 1024)
    path = PurePosixPath(name)
    if path.is_absolute() or "\\" in name or any(p in ("", ".", "..") for p in name.split("/")):
        raise ValueError("Invalid repository relative path")
    return name


def _git(root: Path, *args: str) -> bytes | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, check=False, timeout=10
        )
        return result.stdout if result.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def validate_package_view(value: object) -> None:
    """Decode omission counts separately from all text used for rankings."""
    if not isinstance(value, dict) or set(cast(Record, value)) != {
        "omitted_prefix_entries",
        "acceptance_entries",
    }:
        raise ValueError("Invalid advisory view")
    view = cast(Record, value)
    total = _number(view["acceptance_entries"], 64, "acceptance count")
    _number(view["omitted_prefix_entries"], total, "omitted prefix count")


def advisory_package_text(
    objective: str, acceptance: list[str]
) -> tuple[str, dict[str, int] | None]:
    """Keep the objective and the longest whole suffix in source order, without adding tokens."""
    if len(acceptance) > 64 or len(set(acceptance)) != len(acceptance):
        raise ValueError("Invalid advisory acceptance list")
    fields = [objective, *acceptance]
    if any("\x00" in _text(part, "advisory package field", 8000) for part in fields):
        raise ValueError("Invalid advisory package field")
    full = _text("\n".join(fields), "package text")
    if len(full) <= ADVISORY_TEXT:
        return full, None
    # The bounded objective always fits. Positions do not imply priority.
    remaining = ADVISORY_TEXT - len(objective)
    omitted = len(acceptance)
    while omitted and len(acceptance[omitted - 1]) + 1 <= remaining:
        remaining -= len(acceptance[omitted - 1]) + 1
        omitted -= 1
    return "\n".join([objective, *acceptance[omitted:]]), {
        "omitted_prefix_entries": omitted,
        "acceptance_entries": len(acceptance),
    }


def build_corpus(root: Path, catalogue: Path | None = None, *, advisory: bool = False) -> Record:
    """Reuse the shared manifest, binding source bytes even on a dirty tree."""
    root = _safe_path(root).resolve(strict=True)
    manifest_raw = _read_bytes(root / MANIFEST_PATH)
    manifest = _decode(manifest_raw)
    repository = _text(manifest.get("repository"), "repository", 200)
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is None:
        raise ValueError("Invalid repository")
    sources: dict[str, tuple[str, bytes]] = {}
    directory = manifest.get("packages_dir")
    if directory is not None:
        paths = sorted(_safe_path(root / _relative(directory)).iterdir())
        if not 1 <= len(paths) <= MAX_DOCUMENTS:
            raise ValueError("Invalid package count")
        packages: list[Record] = []
        total_bytes = 0
        for path in paths:
            if path.suffix != ".json":
                raise ValueError("Unexpected package directory entry")
            raw = _read_bytes(path, MAX_PACKAGE_BYTES)
            total_bytes += len(raw)
            if total_bytes > MAX_JSON_BYTES:
                raise ValueError("Conductor package bytes exceed the total bound")
            package = _decode(raw)
            if package.get("id") != path.stem:
                raise ValueError("Package filename mismatch")
            packages.append(package)
            sources[path.stem] = (path.relative_to(root).as_posix(), raw)
    else:
        packages = _rows(manifest, "packages", MAX_DOCUMENTS)
        sources = {package["id"]: (MANIFEST_PATH, manifest_raw) for package in packages}
    if load_manifest(root).get("packages") != packages:
        raise ValueError("Manifest changed during preparation")
    _ids([package.get("id") for package in packages])
    head_raw = _git(root, "rev-parse", "--verify", "HEAD")
    head = head_raw.decode("ascii").strip() if head_raw else ""
    if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head) is None:
        head = ""

    def source_fields(name: str, raw: bytes) -> Record:
        same = bool(head) and _git(root, "show", f"{head}:{name}") == raw
        return {
            "source_path": name,
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_url": (
                f"https://github.com/{repository}/blob/{head}/{quote(name)}" if same else None
            ),
        }

    documents: list[Record] = []
    for package in packages:
        package_id = _text(package.get("id"), "package identifier", 128)
        if WP.fullmatch(package_id) is None:
            raise ValueError("Invalid work-package identifier")
        acceptance: Any = package.get("acceptance")
        if not isinstance(acceptance, list) or len(cast(list[Any], acceptance)) > 512:
            raise ValueError("Invalid acceptance list")
        objective = _text(package.get("objective"), "objective")
        criteria = [_text(part, "acceptance") for part in cast(list[Any], acceptance)]
        text, view = (
            advisory_package_text(objective, criteria)
            if advisory
            else ("\n".join([objective, *criteria]), None)
        )
        name, raw = sources[package_id]
        documents.append(
            {
                "id": f"package:{package_id}",
                "kind": "package",
                "title": _text(package.get("title", package_id), "package title", 2048),
                "text": _text(text, "package text"),
                "package_status": _text(package.get("status"), "package status", 128),
                **source_fields(name, raw),
                **({"advisory_view": view} if view else {}),
            }
        )
    if catalogue is not None:
        path = _safe_path(catalogue if catalogue.is_absolute() else root / catalogue)
        name = _relative(path.relative_to(root).as_posix())
        raw = _read_bytes(path)
        for candidate in _rows(_decode(raw), "candidates", MAX_DOCUMENTS, allow_empty=advisory):
            if candidate.get("kind") not in ("label", "precedent"):
                raise ValueError("Catalogue may add only labels and precedents")
            documents.append(
                {
                    "id": candidate["id"],
                    "kind": candidate["kind"],
                    "title": candidate.get("title"),
                    "text": candidate.get("text"),
                    "package_status": None,
                    **source_fields(name, raw),
                }
            )
    corpus = sealed(
        {
            "schema_version": 1,
            "documents": documents,
            "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
        },
        "corpus_sha256",
    )
    validate_corpus(corpus)
    return corpus


def prepare(root: Path, cases: Record, catalogue: Path | None = None) -> tuple[Record, Record]:
    scope = cases.get("evaluation_scope", SCOPE)
    if scope not in (SCOPE, ADVISORY_SCOPE):
        raise ValueError("Only public development cases are supported")
    corpus = build_corpus(root, catalogue, advisory=scope == ADVISORY_SCOPE)
    if "queries_sha256" in cases:
        validate_queries(cases)
    queries = sealed(
        {"schema_version": 1, "evaluation_scope": scope, "items": cases.get("items")},
        "queries_sha256",
    )
    items = validate_queries(queries)
    known = {document["id"] for document in corpus["documents"]}
    if any(set(item["relevant_ids"]) - known for item in items):
        raise ValueError("Relevance refers to an unknown document")
    return corpus, queries


def reciprocal_rank_fusion(
    lexical_ids: list[str],
    dense_ids: list[str],
    *,
    top_k: int = 10,
    exact_ids: list[str] | None = None,
) -> list[str]:
    top_k = _number(top_k, MAX_DOCUMENTS, "top_k")
    exact = _ids(exact_ids or [])
    if len(exact) > top_k:
        raise ValueError("Exact identifiers exceed the retrieval budget")
    scores: dict[str, float] = {}
    for ranking in (_ids(lexical_ids), _ids(dense_ids)):
        for position, identifier in enumerate(ranking, 1):
            scores[identifier] = scores.get(identifier, 0.0) + 1.0 / (60 + position)
    remaining = sorted(
        (item for item in scores if item not in exact), key=lambda item: (-scores[item], item)
    )
    return exact + remaining[: top_k - len(exact)]


def _vectors(
    receipt: Record, field: str, expected: set[str], dimension: int
) -> dict[str, list[float]]:
    result: dict[str, list[float]] = {}
    for row in _rows(receipt, field, MAX_DOCUMENTS if field == "documents" else MAX_QUERIES):
        values: Any = row.get("vector")
        if not isinstance(values, list) or len(cast(list[Any], values)) != dimension:
            raise ValueError("Vector dimension mismatch")
        vector: list[float] = []
        for value in cast(list[Any], values):
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Vectors must contain finite numbers")
            vector.append(float(value))
        norm = math.hypot(*vector)
        if not math.isfinite(norm) or abs(norm - 1.0) > 1e-4:
            raise ValueError("Vectors must have unit norm")
        result[row["id"]] = [value / norm for value in vector]
    if set(result) != expected:
        raise ValueError("Vector identifiers do not cover the input exactly")
    return result


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9_-]+", value.casefold()))


def rank_candidates(
    corpus: Record, queries: Record, receipt: Record, *, top_k: int
) -> tuple[list[Record], dict[str, dict[str, float]]]:
    """Rank sealed text inputs without access to labels or relevance judgments."""
    _check_seal(corpus, "corpus_sha256")
    _check_seal(queries, "queries_sha256")
    documents = _rows(corpus, "documents", MAX_DOCUMENTS)
    items = _rows(queries, "items", MAX_QUERIES)
    top_k = _number(top_k, MAX_DOCUMENTS, "top_k")
    _check_seal(receipt, "receipt_sha256")
    for field, value in (("corpus_sha256", corpus), ("queries_sha256", queries)):
        if receipt.get(field) != value[field]:
            raise ValueError("Embedding receipt does not match the inputs")
    spec: Any = receipt.get("embedding_spec")
    if not isinstance(spec, dict):
        raise ValueError("Missing embedding specification")
    dimension = _number(cast(Record, spec).get("dimensions"), MAX_DIMENSIONS, "dimensions")
    known = {document["id"] for document in documents}
    document_vectors = _vectors(receipt, "documents", known, dimension)
    query_vectors = _vectors(receipt, "queries", {item["id"] for item in items}, dimension)
    tokens = {doc["id"]: _tokens(doc["title"] + "\n" + doc["text"]) for doc in documents}
    packages = {
        doc["id"][8:].upper(): doc["id"]
        for doc in documents
        if doc.get("kind") == "package" and doc["id"].startswith("package:")
    }
    output: list[Record] = []
    complete_scores: dict[str, dict[str, float]] = {}
    for item in items:
        query = item["title"] + "\n" + item["current_text"]
        explicit = list(dict.fromkeys(match.upper() for match in WP.findall(query)))
        exact = [packages[identifier] for identifier in explicit if identifier in packages]
        query_tokens = _tokens(query)
        lexical_scores = {
            identifier: (
                len(query_tokens & words) / math.sqrt(len(query_tokens) * len(words))
                if query_tokens and words
                else 0.0
            )
            for identifier, words in tokens.items()
        }
        lexical = sorted(
            (identifier for identifier in known if lexical_scores[identifier] > 0),
            key=lambda identifier: (-lexical_scores[identifier], identifier),
        )
        scores = {
            identifier: max(
                -1.0,
                min(
                    1.0,
                    math.fsum(
                        left * right
                        for left, right in zip(query_vectors[item["id"]], vector, strict=True)
                    ),
                ),
            )
            for identifier, vector in document_vectors.items()
        }
        dense = sorted(known, key=lambda identifier: (-scores[identifier], identifier))
        complete_scores[item["id"]] = scores
        output.append(
            {
                "id": item["id"],
                "exact_ids": exact,
                "unresolved_package_ids": [key for key in explicit if key not in packages],
                "lexical": reciprocal_rank_fusion(lexical, [], top_k=top_k, exact_ids=exact),
                "dense": reciprocal_rank_fusion([], dense, top_k=top_k, exact_ids=exact),
                "hybrid": reciprocal_rank_fusion(lexical, dense, top_k=top_k, exact_ids=exact),
            }
        )
    return output, complete_scores


def retrieve(corpus: Record, queries: Record, receipt: Record, top_k: int = 5) -> Record:
    documents, items = validate_corpus(corpus), validate_queries(queries)
    known = {document["id"] for document in documents}
    if any(set(item["relevant_ids"]) - known for item in items):
        raise ValueError("Relevance refers to an unknown document")
    output, complete_scores = rank_candidates(corpus, queries, receipt, top_k=top_k)
    spec = receipt["embedding_spec"]
    return sealed(
        {
            "schema_version": 1,
            "evaluation_scope": queries["evaluation_scope"],
            "corpus_sha256": corpus["corpus_sha256"],
            "queries_sha256": queries["queries_sha256"],
            "embedding_receipt_sha256": receipt["receipt_sha256"],
            "embedding_spec": spec,
            "top_k": top_k,
            "document_ids": sorted(known),
            "items": output,
            "complete_scores": complete_scores,
            "advisory_only": True,
            "writes_performed": False,
            "labels_applied": [],
            "promotes_readiness": False,
        },
        "report_sha256",
    )


def evaluate(report: Record, queries: Record) -> Record:
    items = validate_queries(queries)
    _check_seal(report, "report_sha256")
    if (
        report.get("queries_sha256") != queries["queries_sha256"]
        or report.get("evaluation_scope") != queries["evaluation_scope"]
    ):
        raise ValueError("Report and queries differ")
    top_k = _number(report.get("top_k"), MAX_DOCUMENTS, "top_k")
    known = set(_ids(report.get("document_ids")))
    rows = _rows(report, "items", MAX_QUERIES)
    if {row["id"] for row in rows} != {item["id"] for item in items}:
        raise ValueError("Report query coverage differs")
    by_id = {row["id"]: row for row in rows}
    metrics: dict[str, list[tuple[float, float]]] = {
        key: [] for key in ("lexical", "dense", "hybrid")
    }
    judged: list[Record] = []
    for item in items:
        relevant = set(item["relevant_ids"])
        if relevant - known:
            raise ValueError("Unknown relevance identifier")
        detail: Record = {"id": item["id"], "judgement": "judged" if relevant else "unjudged"}
        for method, values in metrics.items():
            ranking = _ids(by_id[item["id"]].get(method))
            if len(ranking) > top_k or set(ranking) - known:
                raise ValueError("Invalid report ranking")
            if relevant:
                recall = len(set(ranking) & relevant) / len(relevant)
                reciprocal = next(
                    (
                        1.0 / rank
                        for rank, identifier in enumerate(ranking, 1)
                        if identifier in relevant
                    ),
                    0.0,
                )
                values.append((recall, reciprocal))
                detail[method] = {"recall_at_k": recall, "reciprocal_rank": reciprocal}
        judged.append(detail)
    positive = len(metrics["lexical"])
    return sealed(
        {
            "schema_version": 1,
            "evaluation_scope": queries["evaluation_scope"],
            "report_sha256": report["report_sha256"],
            "queries_sha256": queries["queries_sha256"],
            "development_only": True,
            "held_out": False,
            "label_writing_qualified": False,
            "top_k": top_k,
            "judged_queries": positive,
            "unjudged_queries": len(items) - positive,
            "metrics": {
                method: {
                    "mean_recall_at_k": (
                        math.fsum(pair[0] for pair in values) / positive if positive else None
                    ),
                    "mrr": math.fsum(pair[1] for pair in values) / positive if positive else None,
                }
                for method, values in metrics.items()
            },
            "items": judged,
        },
        "evaluation_sha256",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser("prepare")
    preparation.add_argument("--repo-root", type=Path, default=Path("."))
    preparation.add_argument("--cases", type=Path, required=True)
    preparation.add_argument("--catalogue", type=Path)
    preparation.add_argument("--corpus-output", type=Path, required=True)
    preparation.add_argument("--queries-output", type=Path, required=True)
    retrieval = commands.add_parser("retrieve")
    for name in ("corpus", "queries", "embeddings", "output"):
        retrieval.add_argument(f"--{name}", type=Path, required=True)
    retrieval.add_argument("--top-k", type=int, default=5)
    evaluation = commands.add_parser("evaluate")
    for name in ("report", "queries", "output"):
        evaluation.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            targets = [_new_output(args.corpus_output), _new_output(args.queries_output)]
            if targets[0] == targets[1]:
                raise ValueError("Preparation outputs must differ")
            corpus, queries = prepare(args.repo_root, read_json(args.cases), args.catalogue)
            write_json(targets[0], corpus)
            write_json(targets[1], queries)
        elif args.command == "retrieve":
            write_json(
                args.output,
                retrieve(
                    read_json(args.corpus),
                    read_json(args.queries),
                    read_json(args.embeddings),
                    args.top_k,
                ),
            )
        else:
            write_json(args.output, evaluate(read_json(args.report), read_json(args.queries)))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        parser.exit(2, f"Dense retrieval failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
