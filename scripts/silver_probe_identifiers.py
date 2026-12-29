"""Check exact GSE299394 probe coverage. Only aggregate results leave the job."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Iterable
from http.client import HTTPException
from pathlib import Path
from typing import Any, cast

import epic_reference as epic
import layered_hybrid_graphrag as graph
import silver_feature_lake as silver
import silver_gene_identifiers as genes
from expression_silver import require, sha256_file
from graphrag_snapshot import canonical, read_record

ROOT = Path(__file__).resolve().parents[1]
INDEX = "research/qualification/public-epic-coverage-2026-12-28/index.json"
INDEX_SHA256 = "c5c534dc437d3aec44642b69e614089efb7bb590430e7fd09023ee6328a9c9c0"
REFERENCE = "research/contracts/epic-platform-reference-v1.json"
Record = dict[str, Any]
Position = tuple[str, int]
Anchor = tuple[str, int, str, int]


def reviewed_index(root: Path) -> Record:
    require(sha256_file(root / INDEX) == INDEX_SHA256, "probe inventory differs")
    index = read_record(root / INDEX, 16384)
    require(
        sha256_file(root / REFERENCE) == index["reference"]["contract_sha256"], "reference differs"
    )
    return index


def read_map(index: Record) -> bytes:
    """Retry transport failures only. The shared reader closes each response."""
    for delay in (1, 2):
        try:
            return genes.feature_map_bytes(index)
        except genes.PublicReadError:
            time.sleep(delay)
    return genes.feature_map_bytes(index)


def read_axis(index: Record) -> list[str]:
    """Read only the reviewed feature map. Reject any change in scope or schema."""
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    pc = importlib.import_module("pyarrow.compute")
    require(pa.__version__ == "26.0.1", "unqualified Arrow reader")
    with pq.ParquetFile(pa.BufferReader(read_map(index))) as source:
        table = source.read(use_threads=False)
    labels = {
        "dataset_id": index["dataset_id"],
        "source_sha256": index["source_sha256"],
        "mapping_status": "unmapped",
    }
    nulls = ("genome_build", "entity_id", "gene_symbol")
    names = [
        "dataset_id",
        "source_sha256",
        "probe_id",
        "genome_build",
        "mapping_status",
        "entity_id",
        "gene_symbol",
    ]
    require(
        table.schema == pa.schema([(key, pa.string()) for key in names])
        and table.num_rows == index["comparison"]["probes"]
        and all(pc.unique(table[k]).to_pylist() == [v] for k, v in labels.items())
        and all(table[k].null_count == table.num_rows for k in nulls)
        and table["probe_id"].null_count == 0,
        "expected the unchanged unmapped public axis",
    )
    return cast(list[str], table["probe_id"].to_pylist())


def compare(
    keys: list[str], orders: Iterable[list[str]], coordinates: Iterable[list[str]], rows: int
) -> Record:
    """Join literal IDs in Silver order. Count shared sites across the entire reference."""
    require(
        bool(keys)
        and len(set(keys)) == len(keys)
        and all(epic.canonical_cpg("EPIC", k) == k for k in keys),
        "expected unique full EPIC CpG identifiers",
    )
    copies: Counter[Position] = Counter()
    reference: dict[str, tuple[int, Anchor | None]] = {}
    for i, (order, coord) in enumerate(zip(orders, coordinates, strict=True), 1):
        key = order[0]
        require(bool(key) and key not in reference, "missing or duplicate reference identifier")
        pos = epic.coordinate(coord)
        anchor = None
        if pos is not None:
            copies[pos[:2]] += 1
            anchor = (*pos, int(coord[3]))
        reference[key] = (i, anchor)
    require(len(reference) == rows, "incomplete reference")
    sites: set[Position] = set()
    shared: set[Position] = set()
    ambiguous = 0
    axis = hashlib.sha256()
    relation = hashlib.sha256()
    for key in keys:
        if key not in reference:
            raise ValueError("probe absent from the reference")
        ordinal, point = reference[key]
        if point is None:
            raise ValueError("reference position unavailable")
        location = point[:2]
        sites.add(location)
        status = "single_identifier_at_coordinate"
        if copies[location] > 1:
            status = "multiple_identifiers_at_coordinate"
            ambiguous += 1
            shared.add(location)
        axis.update((key + "\n").encode())
        relation.update(canonical([key, ordinal, point, status]) + b"\n")
    return dict(
        probes=len(keys),
        reference_only=rows - len(keys),
        single_identifier_at_coordinate=len(keys) - ambiguous,
        multiple_identifiers_at_coordinate=ambiguous,
        distinct_coordinates=len(sites),
        shared_coordinates=len(shared),
        reference_ids_at_shared_coordinates=sum(copies[site] for site in shared),
        axis_sha256=axis.hexdigest(),
        relation_sha256=relation.hexdigest(),
    )


def check_reference(folder: Path, keys: list[str]) -> Record:
    contract = epic.load_contract(ROOT / REFERENCE)
    platform = cast(Record, contract["platforms"])["EPIC"]
    order = folder / "ordering.tsv.gz"
    coordinates = folder / "coordinates.tsv.gz"
    for name, path in (("ordering", order), ("coordinates", coordinates)):
        epic.fetch_asset(platform[name], path)
    n = platform["rows"]
    return compare(
        keys,
        epic.table_rows(order, epic.ORDER_HEADER, n),
        epic.table_rows(coordinates, epic.COORD_HEADER, n),
        n,
    )


def verify(snapshot: Record) -> Record:
    accepted, _ = graph.verify_graph_gate(snapshot)
    require(accepted and snapshot.get("hub_repository") == graph.HUB_REPOSITORY, "unverified graph")
    index = reviewed_index(ROOT)
    published = silver.received_methylation(ROOT)
    if published is None:
        raise ValueError("missing reviewed publication")
    sources = [
        v["received_silver"]
        for v in snapshot["layers"]["layer_0_provenance"]["nodes"]
        if "received_silver" in v and v["received_silver"].get("modality") == "methylation"
    ]
    require(
        canonical(sources) == canonical([published])
        and published["participant_measurements"] is False
        and published["scientific_admission"] is False
        and published["publication_verified"] is True
        and published["remote_read_verified"] is True
        and all(
            published[k] == index[k] for k in ("receipt_sha256", "normalization_id", "hub_revision")
        )
        and published["objects"].count(index["object"]) == 1,
        "expected the single reviewed public methylation receipt",
    )
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        keys = read_axis(index)
        result = check_reference(folder, keys)
        require(canonical(result) == canonical(index["comparison"]), "probe comparison differs")
    return dict(
        snapshot_id=snapshot["snapshot_id"],
        input_graph_rev=graph.input_graph_rev(snapshot),
        index_sha256=INDEX_SHA256,
        verified=True,
        **index,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = verify(read_record(args.snapshot, graph.MAX_SNAPSHOT_BYTES))
    except (OSError, HTTPException, ImportError, ValueError, KeyError, TypeError) as exc:
        print("Probe verification failed", type(exc).__name__, file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
