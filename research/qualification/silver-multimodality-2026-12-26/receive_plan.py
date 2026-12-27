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
# (Rows, footer length) in table order, from the reviewed publications and
# their Parquet trailers. The fourth methylation table is a file index.
NAMES = ("features", "sample_metadata", "feature_entity_map", "source_index")
TABLES = {
    50564610729: ((12, 1245), (1, 1252), (12, 1907)),
    51935104915: ((13_922_864, 66343), (17, 2038), (818_992, 1639), (50, 6245)),
    51975054632: ((4_825_344, 19675), (192, 2389), (25_132, 1417)),
    51977204997: ((214_764, 2284), (32, 2239), (16, 1220)),
    52084566052: ((1302, 1636), (14, 1618), (93, 1893)),
}
# Sorted [producer run, hf URI, bytes, SHA-256] tuples from the publisher receipts.
ALLOWLIST = "29637364b9e407d5cfead875fd20963a95d85c266f6c34209dc448d13b1c1454"

# Validate declared lengths of logged responses after a successful count.
# Redirect targets, request URLs and other headers must stay out of receipts.
GETS = """
    SELECT response.status,
           [h.value FOR h IN map_entries(request.headers) IF lower(h.key) = 'range'],
           [h.value FOR h IN map_entries(response.headers) IF lower(h.key) = 'content-range'],
           [h.value FOR h IN map_entries(response.headers) IF lower(h.key) = 'content-length'],
           [h.value FOR h IN map_entries(response.headers)
                    IF lower(h.key) = 'content-encoding' AND lower(h.value) != 'identity']
    FROM duckdb_logs_parsed('HTTP') WHERE request.type = 'GET' ORDER BY timestamp
"""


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


def configure(db):
    # DuckDB's default prefetch can read a whole small file even with HTTP 206.
    db.execute("SET auto_fallback_to_full_download=false")
    db.execute("SET disable_parquet_prefetching=true")
    db.execute("SET enable_external_file_cache=false")
    db.execute("SET redact_http_logs=true")
    db.execute("CALL enable_logging('HTTP', storage='memory')")


def checked_bytes(requests, size, footer):
    gs.require(0 < footer <= 1_048_576 and footer + 12 < size, "Invalid Silver footer")
    expected = []
    for first, last in ((size - 8, size - 1), (size - 8 - footer, size - 9)):
        expected.append(
            (
                "PartialContent_206",
                [f"bytes={first}-{last}"],
                [f"bytes {first}-{last}/{size}"],
                [str(last - first + 1)],
                [],
            )
        )
    gs.require(requests == expected, "Unexpected DuckDB Silver ranges")
    return sum(int(row[3][0]) for row in requests)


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
        expected, footer = TABLES[run][NAMES.index(name)]
        db.execute("CALL truncate_duckdb_logs()")
        rows = db.execute("SELECT count(*) FROM read_parquet(?)", [uri]).fetchall()
        gs.require(rows == [(expected,)] and type(rows[0][0]) is int, "Unexpected Silver row count")
        observed = checked_bytes(db.execute(GETS).fetchall(), obj["size_bytes"], footer)
        results.append(
            {
                "run": run,
                "table": name,
                "uri_sha256": hashlib.sha256(uri.encode()).hexdigest(),
                "rows": rows[0][0],
                "range_status": 206,
                "prefix_bytes": len(data),
                "duckdb_bytes": observed,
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
        configure(db)
        observations = read_tables(tables, db)
    return {
        "verified": True,
        "source_revision": os.environ["GITHUB_SHA"],
        "input_graph_rev": gs.graph.input_graph_rev(graph),
        "snapshot_id": graph["snapshot_id"],
        "selection_sha256": ALLOWLIST,
        "duckdb": duckdb.__version__,
        "tables": observations,
        "scope": "public_prefix_and_footer_count_only",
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
