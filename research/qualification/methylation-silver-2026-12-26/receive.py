"""Recheck the received public Silver release using immutable hf:// range queries."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import duckdb
import public_projection as projection
import silver_feature_lake as lake
from inspect_tables import prefix, source_url, verify_metadata


def check_index(db, path):
    expected = projection.source_index(projection.ms.plan())
    observed = db.read_parquet(path).order("object_path").limit(len(expected) + 1).to_arrow_table()
    if not observed.equals(expected):
        raise ValueError("Different public index")
    return len(observed)


def read_index(uri, temporary):
    with duckdb.connect(
        config={
            "threads": 2,
            "memory_limit": "256MB",
            "temp_directory": str(Path(temporary) / "index-spill"),
        }
    ) as db:
        db.execute("LOAD httpfs")
        db.execute("SET http_timeout=90")
        return check_index(db, uri)


def check():
    projection.hosted()
    record = lake.received_methylation()
    if record is None:
        raise ValueError("Missing receipt")
    revision = record["hub_revision"]
    objects = record["objects"]
    verify_metadata(objects, revision)
    # Request a tiny prefix explicitly. The receipt verifier needs an actual 206
    # with the exact Content-Range and never accepts an unbounded 200 fallback.
    (features,) = [o for o in objects if o["path_in_repo"].endswith("/features.parquet")]
    if prefix(source_url(features, revision), features["size_bytes"], 4) != b"PAR1":
        raise ValueError("Different Parquet prefix")
    uris = record["table_uris"]
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
        actual = projection.query(
            [uris[Path(name).stem] for name in projection.matrix.TABLES],
            remote=True,
            temporary=folder,
        )
        # JSON types are part of the receipt. Equal floats can otherwise pass for counts.
        if json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(
            record["query"], sort_keys=True, allow_nan=False
        ):
            raise ValueError("Different grouped query")
        count = read_index(uris["source_index"], folder)
        if type(count) is not int or count != record["source_index_rows"]:
            raise ValueError("Different file count")
    return {
        "schema_version": 1,
        "run_id": os.environ["GITHUB_RUN_ID"],
        "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "revision": os.environ["GITHUB_SHA"],
        "publication_run_id": record["publication_run_id"],
        "hub_revision": revision,
        "receipt_sha256": record["receipt_sha256"],
        "normalization_id": record["normalization_id"],
        "objects_verified": len(objects),
        "source_index_rows": count,
        "duckdb_uri_scheme": "hf",
        "range_response": 206,
        "readback_verified": True,
        "query": actual,
        "participant_measurements": False,
        "scientific_admission": False,
    }


def main():
    try:
        result = check()
    except Exception as exc:
        # Native HTTP and engine exceptions can include signed redirect URLs.
        print(json.dumps({"readback_verified": False, "failure_type": type(exc).__name__}))
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
