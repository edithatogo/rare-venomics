"""Count rows at the reviewed Silver addresses recorded on the graph, without materializing tables."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / "methylation-silver-2026-12-26"),
    str(HERE.parents[2] / "scripts"),
]

import graphrag_snapshot as gs  # noqa: E402
from inspect_tables import hosted, prefix, source_url  # noqa: E402

SNAPSHOT = Path("artifacts/medallion/graphrag-snapshot.json")
# Counts from the four published projections, in table order. The fourth
# methylation table contains only the factual file index.
NAMES = ("features", "sample_metadata", "feature_entity_map", "source_index")
COUNTS = {
    50564610729: (12, 1, 12),
    51935104915: (13_922_864, 17, 818_992, 50),
    51975054632: (4_825_344, 192, 25_132),
    51977204997: (214_764, 32, 16),
}
# Sorted [producer run, hf URI, bytes, SHA-256] tuples from the publisher receipts.
ALLOWLIST = "3a53530f994ee713658447de29fa77254ea863bdf15e76f2195905147afd7574"


def selected(graph):
    ok, _ = gs.graph.verify_graph_gate(graph)
    gs.require(ok, "Invalid graph")
    tables = []
    for node in graph["layers"]["layer_0_provenance"]["nodes"]:
        if "received_silver" not in node:
            continue
        ref = node["received_silver"]
        uris = dict(ref["table_uris"])
        if "source_index_uri" in ref:
            uris["source_index"] = ref["source_index_uri"]
        base = f"hf://datasets/{gs.graph.HUB_REPOSITORY}@{ref['hub_revision']}/"
        for obj in ref["objects"]:
            path = obj["path_in_repo"]
            if path.endswith(".parquet"):
                uri = base + path
                gs.require(uris.pop(Path(path).stem, None) == uri, "Unexpected Silver URI")
                tables.append((ref["publication_run_id"], uri, obj))
        gs.require(not uris, "Missing Silver object")
    targets = sorted([run, uri, obj["size_bytes"], obj["sha256"]] for run, uri, obj in tables)
    gs.require(gs.digest(targets) == ALLOWLIST, "Silver selection changed")
    return tables


def read_tables(tables, db):
    results = []
    for run, uri, obj in tables:
        name = Path(obj["path_in_repo"]).stem
        revision = uri.split("@", 1)[1].split("/", 1)[0]
        url = source_url(obj, revision)
        expected_url = uri.replace("hf://", "https://huggingface.co/", 1).replace(
            "@", "/resolve/", 1
        )
        gs.require(url == expected_url, "Different Silver destination")
        data = prefix(url, obj["size_bytes"], 4)
        gs.require(data == b"PAR1", "Different Parquet prefix")
        rows = db.execute("SELECT count(*) FROM read_parquet(?)", [uri]).fetchall()
        expected = COUNTS[run][NAMES.index(name)]
        gs.require(rows == [(expected,)] and type(rows[0][0]) is int, "Unexpected Silver row count")
        results.append(
            {
                "run": run,
                "table": name,
                "uri_sha256": hashlib.sha256(uri.encode()).hexdigest(),
                "rows": rows[0][0],
                "range_status": 206,
                "prefix_bytes": len(data),
            }
        )
    return results


def check():
    hosted()
    graph = gs.read_record(SNAPSHOT)
    tables = selected(graph)
    _, _, duckdb = gs.projection_libraries()
    with duckdb.connect(config={"threads": 2, "memory_limit": "256MB"}) as db:
        db.execute("INSTALL httpfs")
        db.execute("LOAD httpfs")
        db.execute("SET enable_server_cert_verification=true")
        db.execute("SET http_timeout=45")
        observations = read_tables(tables, db)
    return {
        "verified": True,
        "source_revision": os.environ["GITHUB_SHA"],
        "input_graph_rev": gs.graph.input_graph_rev(graph),
        "snapshot_id": graph["snapshot_id"],
        "selection_sha256": ALLOWLIST,
        "duckdb": duckdb.__version__,
        "tables": observations,
        "scope": "public_prefix_and_count_only",
        "scientific_admission": False,
    }


def main():
    try:
        result = check()
    except Exception as exc:
        # HTTP client errors may contain signed redirect URLs.
        print(json.dumps({"verified": False, "failure_type": type(exc).__name__}))
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
