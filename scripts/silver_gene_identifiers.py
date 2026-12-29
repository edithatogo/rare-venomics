"""Reconstruct a public HGNC identifier index for two immutable Silver feature maps."""

from __future__ import annotations

import csv
import hashlib
import importlib
import io
import json
import re
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Any, cast

import dense_encoder as dense
import expression_silver as expression
import silver_feature_lake as silver
from expression_silver import require

INDEX = "research/qualification/public-feature-identifiers-2026-12-28/index.json"
INDEX_SHA256 = "2108a1d5157175b0aff00eba8a7cdf19642e0de7a4ceb53be7ed14ba83fa87c8"
# The graph publisher, the factorial planner and Gold cache bind the same inputs.
SOURCES = (
    "scripts/expression_silver.py",
    "scripts/silver_gene_identifiers.py",
    expression.HGNC_REGISTRY,
    silver.MULTIMODAL_RECEIPT,
    INDEX,
)
TARGET = "anchor:gene:ontology_root"
RELATION = "has_public_gene_identifier_index"
HGNC = re.compile(r"HGNC:[1-9][0-9]{0,8}")
Record = dict[str, Any]
Binding = tuple[str, str | None, str]


def _pinned(root: Path, name: str, digest: str) -> Record:
    blob = dense.read_bounded(root / name, 32 * 1024)
    require(hashlib.sha256(blob).hexdigest() == digest, "changed identifier evidence")
    return dense.parse_json_object(blob)


def references(root: Path) -> tuple[Record, Record]:
    index = _pinned(root, INDEX, INDEX_SHA256)
    registry = _pinned(root, expression.HGNC_REGISTRY, index["authority_registry_sha256"])
    return index, registry


def edges(root: Path, plan: Record) -> list[Record]:
    """Link actual public releases to the authority, leaving planning descriptors alone."""
    index, registry = references(root)
    links: list[Record] = []
    for modality, profile in index["modalities"].items():
        candidate = plan.get("received_" + modality)
        if not isinstance(candidate, dict):
            raise ValueError("Missing reviewed Silver identifier publication")
        ref = cast(Record, candidate)
        require(
            ref["publication_verified"] is True
            and ref["remote_read_verified"] is True
            and ref["scientific_admission"] is False
            and ref["participant_measurements"] is False
            and ref["receipt_sha256"] == silver.MULTIMODAL_RECEIPT_SHA256
            and ref["modality"] == modality,
            "expected reviewed non-participant Silver publication",
        )
        (item,) = [
            v for v in ref["objects"] if v["path_in_repo"].endswith("/feature_entity_map.parquet")
        ]
        links.append(
            {
                "source": "release:" + min(ref["source_manifests"]),
                "relation": RELATION,
                # An index address cannot supply a confirmed study neighbour.
                "status": "identifier_context_only",
                "target": TARGET,
                "identifier_index": {
                    "scope": index["scope"],
                    "authority_sources": registry["sources"],
                    "attribution": index["attribution"],
                    "index_sha256": INDEX_SHA256,
                    "modality": modality,
                    "dataset_id": ref["dataset_id"],
                    "hub_revision": ref["hub_revision"],
                    "object": item,
                    "projection": profile,
                    "subject_linkage": False,
                    "scientific_admission": False,
                },
            }
        )
    return links


class PublicReadError(ValueError):
    """A network error occurred before the immutable input could be verified."""


def _download(url: str, size: int, sha256: str) -> bytes:
    """Only immutable registry inputs, in memory, before parsing any content."""
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            require(
                response.status == 200
                and response.geturl().startswith("https://")
                and response.headers.get("Content-Encoding", "identity") == "identity"
                and response.headers.get("Content-Length", str(size)) == str(size),
                "unexpected public identifier response",
            )
            data: bytes = response.read(size + 1)
    except (HTTPException, OSError) as error:
        if isinstance(error, urllib.error.HTTPError):
            with suppress(HTTPException, OSError):
                error.close()
        raise PublicReadError("public identifier read failed") from None
    require(
        len(data) == size and hashlib.sha256(data).hexdigest() == sha256, "identifier input differs"
    )
    return data


def _rows(raw: bytes) -> Iterator[dict[str, str]]:
    return csv.DictReader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter="\t", strict=True
    )


@dataclass(frozen=True)
class Authority:
    entrez: dict[str, set[str]]
    symbols: dict[str, str]
    alternate: dict[str, set[str]]
    retired: set[str]


def authority(approved: Iterable[dict[str, str]], withdrawn: Iterable[dict[str, str]]) -> Authority:
    """Alternative spellings can veto a match. They never establish one."""
    retired: set[str] = set()
    retired_ids: set[str] = set()
    for old in withdrawn:
        code = old["HGNC_ID"]
        require(HGNC.fullmatch(code) is not None and code not in retired_ids, "invalid retired ID")
        retired_ids.add(code)
        retired.add(old["WITHDRAWN_SYMBOL"])
    entrez: dict[str, set[str]] = defaultdict(set)
    alternate: dict[str, set[str]] = defaultdict(set)
    symbols: dict[str, str] = {}
    ids: set[str] = set()
    for current in approved:
        code, symbol = current["hgnc_id"], current["symbol"]
        require(
            current["status"] == "Approved"
            and HGNC.fullmatch(code) is not None
            and code not in ids
            and code not in retired_ids
            and bool(symbol)
            and symbol not in symbols,
            "invalid approved authority",
        )
        ids.add(code)
        symbols[symbol] = code
        if key := current["entrez_id"]:
            entrez[key].add(code)
        for field in ("alias_symbol", "prev_symbol"):
            for former in current[field].split("|"):
                if former:
                    alternate[former].add(code)
    return Authority(dict(entrez), symbols, dict(alternate), retired)


def _symbol(source: Authority, key: str) -> Binding:
    if key in source.retired:
        return key, None, "withdrawn"
    code = source.symbols.get(key)
    if not code:
        return key, None, "unmatched"
    if source.alternate.get(key, set()) - {code}:
        return key, None, "ambiguous"
    return key, code, "exact"


def _entrez(source: Authority, key: str, row: Record) -> Binding:
    if expression.ERCC_RE.fullmatch(key):
        require(
            row["mapping_status"] == row["feature_class"] == "ercc_spike_in"
            and row["entity_id"] is None
            and row["gene_symbol"] is None,
            "control identity",
        )
        return key, None, "control"
    require(
        expression.DIGITS_RE.fullmatch(key) is not None and row["feature_class"] == "entrez_gene",
        "invalid expression key",
    )
    ids = source.entrez.get(key, set())
    if row["mapping_status"] == "mapped_hgnc_pinned":
        require(
            ids == {row["entity_id"]}
            and source.symbols.get(row["gene_symbol"]) == row["entity_id"],
            "existing HGNC binding changed",
        )
    else:
        require(
            row["mapping_status"] == "held_no_pinned_entrez_map"
            and row["entity_id"] is None
            and row["gene_symbol"] is None,
            "unexpected expression binding",
        )
    if len(ids) == 1:
        return key, next(iter(ids)), "exact"
    return key, None, "ambiguous" if ids else "unmatched"


def relation(source: Authority, rows: Iterable[Record], spec: Record) -> list[Binding]:
    column = spec["projection"]["column"]
    seen: set[str] = set()
    result: list[Binding] = []
    for row in rows:
        key = row[column]
        require(
            row["dataset_id"] == spec["dataset_id"]
            and isinstance(key, str)
            and bool(key)
            and key not in seen,
            "invalid or duplicate feature key",
        )
        seen.add(key)
        if column == "entrez_gene_id":
            result.append(_entrez(source, key, row))
        else:
            require(
                column == "gene_symbol"
                and row["mapping_status"] == "held_unpinned_hgnc_gene"
                and row["entity_id"] is None
                and row["source_edition_count"] == 2,
                "unexpected reference binding",
            )
            result.append(_symbol(source, key))
    return sorted(result, key=lambda row: row[0])


def check_relation(bindings: list[Binding], expected: Record) -> set[str]:
    raw = json.dumps(bindings, separators=(",", ":"), ensure_ascii=False).encode()
    counts = Counter(state for _, _, state in bindings)
    codes = {code for _, code, _ in bindings if code is not None}
    require(
        len(bindings) == expected["rows"]
        and counts == Counter(expected["counts"])
        and len(codes) == counts["exact"]
        and len(raw) == expected["relation_bytes"]
        and hashlib.sha256(raw).hexdigest() == expected["relation_sha256"],
        "identifier projection differs from reference",
    )
    return codes


def feature_map_bytes(spec: Record) -> bytes:
    """Read a pinned public feature map from a verified Silver receipt."""
    item = spec["object"]
    url = expression.hub_resolve_url(spec["hub_revision"], item["path_in_repo"])
    return _download(url, item["size_bytes"], item["sha256"])


def _map_rows(spec: Record) -> list[Record]:
    try:
        pa: Any = importlib.import_module("pyarrow")
        pq: Any = importlib.import_module("pyarrow.parquet")
    except ImportError:
        raise ValueError("identifier reading requires PyArrow 26.0.1") from None
    require(pa.__version__ == "26.0.1", "unqualified identifier reader")
    blob = feature_map_bytes(spec)
    return cast(list[Record], pq.ParquetFile(pa.BufferReader(blob)).read().to_pylist())


def verify(
    hgnc: str | None = None, expression_id: str | None = None, cpic_symbol: str | None = None
) -> Record:
    """Rebuild both complete relations before answering even a single lookup."""
    require(
        sum(k is not None for k in (hgnc, expression_id, cpic_symbol)) <= 1
        and (hgnc is None or HGNC.fullmatch(hgnc) is not None)
        and (
            expression_id is None
            or re.fullmatch(r"[0-9]{1,12}|ERCC-[0-9A-Za-z_.-]{1,24}", expression_id) is not None
        )
        and (cpic_symbol is None or re.fullmatch(r"[A-Za-z0-9-]{1,32}", cpic_symbol) is not None),
        "expected one public feature key or HGNC identifier",
    )
    by_modality = {"expression": expression_id, "pgx_reference": cpic_symbol}
    root = silver.ROOT
    index, registry = references(root)
    files = [
        _download(item["url"], size, item["sha256"])
        for item, size in zip(registry["sources"], index["authority_sizes"], strict=True)
    ]
    source = authority(_rows(files[0]), _rows(files[1]))
    verified: list[set[str]] = []
    matches: list[Record] = []
    # Only the pinned receipt can supply a URL. Never use a path from a caller's snapshot.
    for edge in edges(root, silver.received_publications(root)):
        spec = edge["identifier_index"]
        bindings = relation(source, _map_rows(spec), spec)
        verified.append(check_relation(bindings, spec["projection"]))
        feature = by_modality[spec["modality"]]
        if hgnc is not None or feature is not None:
            for key, code, status in bindings:
                if feature == key or (status == "exact" and hgnc == code):
                    matches.append(
                        {
                            "source": edge["source"],
                            "modality": spec["modality"],
                            "column": spec["projection"]["column"],
                            "key": key,
                            "hgnc_id": code,
                            "status": status,
                            "hub_revision": spec["hub_revision"],
                            "object": spec["object"],
                        }
                    )
    expression_ids, reference_ids = verified
    require(
        len(expression_ids | reference_ids) == index["exact_distinct"]
        and len(expression_ids & reference_ids) == index["shared_identifiers"],
        "identifier cardinalities differ",
    )
    return {
        "verified": True,
        "index_sha256": INDEX_SHA256,
        "index": index,
        "lookup": "hgnc" if hgnc else next((k for k, v in by_modality.items() if v), None),
        "matches": matches,
    }
