"""Recheck the received public Silver release using immutable hf:// range queries."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import duckdb
import public_projection as projection
import silver_feature_lake as lake
from cohort_input_inventory import same
from inspect_tables import prefix, source_url, verify_metadata

DIRECTORY = Path(__file__).resolve().parent
PLAN = Path("artifacts/medallion/silver-plan.json")


def public_entry():
    """Read the same file as consumers and resolve only the four reviewed addresses."""
    if PLAN.is_symlink() or not PLAN.is_file():
        raise ValueError("Invalid plan")
    raw = PLAN.read_bytes()
    entry = json.loads(raw, object_pairs_hook=projection.ms.unique)["received_methylation"]
    if not entry or not same(entry, lake.received_methylation()):
        raise ValueError("Missing or inconsistent receipt")
    proof = json.loads(
        projection.ms.pinned(
            DIRECTORY / "publication-receiving.json", lake.METHYLATION_RECEIPT_SHA256
        ),
        object_pairs_hook=projection.ms.unique,
    )
    published = proof["publication"]
    revision = published["hub_commit"]
    profile = published["normalization_id"]
    prefix = f"hf://datasets/{projection.ms.HUB}@{revision}/silver/methylation/"
    tables = {Path(n).stem: f"{prefix}gse299394/{profile}/{n}" for n in projection.matrix.TABLES}
    index = f"{prefix}source_index/{profile}/{projection.INDEX}"
    verified = published["remote_qualification"]
    # A plan and its resolver can drift together. Reconstruct the complete
    # public contract from the pinned release before allowing any network read.
    expected = {
        "dataset_id": projection.ACCESSION.lower(),
        "modality": "methylation",
        "status": "historical_publication_verified",
        "source_release_id": proof["source_release_id"],
        "source_manifest_sha256": proof["source_manifest_sha256"],
        "hub_revision": revision,
        "normalization_id": profile,
        "publication_run_id": proof["producer"]["run_id"],
        "publication_verified": True,
        "remote_read_verified": True,
        "participant_measurements": False,
        "scientific_admission": False,
        "joined_rows": verified["query"]["joined_rows"],
        "technical_keys": verified["query"]["technical_keys"],
        "objects": published["objects"],
        "source_index_uri": index,
        "table_uris": tables,
        "receipt_path": lake.METHYLATION_RECEIPT,
        "receipt_sha256": lake.METHYLATION_RECEIPT_SHA256,
        "fresh_execution": False,
    }
    if not same(entry, expected):
        raise ValueError("Unreviewed publication")
    return entry, verified["query"], projection.ms.digest(raw)


def check_index(db, path):
    expected = projection.source_index(projection.ms.plan())
    observed = db.read_parquet(path).order("object_path").limit(len(expected) + 1).to_arrow_table()
    if not observed.equals(expected):
        raise ValueError("Different public index")
    return len(observed)


def check_sample_scope(db, uri):
    """Verify the released column pairs independently of the matrix writer."""
    samples = db.read_parquet(uri).limit(18)
    fields = [
        "dataset_id",
        "source_sha256",
        "sample_id",
        "tissue",
        "condition",
        "batch",
        "platform",
        "source_columns",
        "linkage",
    ]
    if samples.columns != fields or samples.types != ["VARCHAR"] * 7 + ["INTEGER[]", "VARCHAR"]:
        raise ValueError("Different public sample schema")

    # Column 1 holds the probe key. The two measurement blocks start at 2 and 19.
    # Use the full source digest as well as the file-local ID. Row order is immaterial.
    expected = [
        (
            projection.ACCESSION,
            projection.DIGEST,
            f"{projection.DIGEST[:16]}-c{i}",
            None,
            None,
            None,
            "GPL21145",
            [i, i + 17],
            "verified_header_key",
        )
        for i in range(2, 19)
    ]
    if samples.order("sample_id").fetchall() != sorted(expected):
        raise ValueError("Different public sample linkage")


def read_controls(index_uri, sample_uri, temporary):
    with duckdb.connect(
        config={
            "threads": 2,
            "memory_limit": "256MB",
            "temp_directory": str(Path(temporary) / "index-spill"),
        }
    ) as db:
        db.execute("LOAD httpfs")
        db.execute("SET http_timeout=90")
        check_sample_scope(db, sample_uri)
        return check_index(db, index_uri)


def check():
    projection.hosted()
    record, expected, plan_sha256 = public_entry()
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
        if not same(actual, expected):
            raise ValueError("Different grouped query")
        count = read_controls(record["source_index_uri"], uris["sample_metadata"], folder)
        if not same(count, 50):
            raise ValueError("Different file count")
    return {
        "schema_version": 1,
        "plan_sha256": plan_sha256,
        "run_id": os.environ["GITHUB_RUN_ID"],
        "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "revision": os.environ["GITHUB_SHA"],
        "publication_run_id": record["publication_run_id"],
        "hub_revision": revision,
        "receipt_sha256": record["receipt_sha256"],
        "normalization_id": record["normalization_id"],
        "objects_verified": len(objects),
        "source_index_rows": count,
        "table_dataset_id": projection.ACCESSION,
        "source_sha256": projection.DIGEST,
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
