"""Read-only hosted conversion of reviewed public numerical tables in runner scratch."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import duckdb
import matrix
import pyarrow as pa
from inspect_tables import hosted, ms, source_url, verify_metadata

SHARDS = ("primary", "additional", "core", "large-beta", "large-signal", "large-series")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def receive(item, revision, path):
    """Only an exact object, in full, at the selected immutable revision."""
    if path.exists() or path.is_symlink():
        raise ValueError("occupied_destination")
    size = item["size_bytes"]
    request = urllib.request.Request(
        source_url(item, revision), headers={"Accept-Encoding": "identity"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        if (
            response.status != 200
            or int(response.headers.get("Content-Length", size)) != size
            or response.headers.get("Content-Encoding", "identity") != "identity"
        ):
            raise ValueError("response_identity")
        with path.open("xb") as stream:
            try:
                digest = hashlib.sha256()
                remaining = size
                while chunk := response.read(min(4 * 1024**2, remaining + 1)):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("oversize")
                    stream.write(chunk)
                    digest.update(chunk)
                if remaining or digest.hexdigest() != item["sha256"]:
                    raise ValueError("source_identity")
            except Exception:
                path.unlink()
                raise


def select(objects, shard):
    return [s for s in objects if s["format"] == "array_matrix" and s["profile"]["shard"] == shard]


def run_one(item, plan, root):
    started = time.monotonic()
    record = {
        "status": "failed",
        "source_sha256": item["sha256"],
        "source_bytes": item["size_bytes"],
        "filename": item["filename"],
        "publication_verified": False,
        "scientific_admission": False,
    }
    stage = "space"
    try:
        with tempfile.TemporaryDirectory(dir=root) as folder:
            scratch = Path(folder)
            reserve = 2 * 1024**3
            free = shutil.disk_usage(scratch).free
            record["free_bytes_before"] = free
            if free < reserve + 3 * item["size_bytes"]:
                raise ValueError("reserve")
            source = scratch / "matrix.gz"
            stage = "download"
            for attempt in range(3):
                record["attempts"] = attempt + 1
                try:
                    receive(item, plan["hub_revision"], source)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt)
            stage = "convert"
            output = scratch / "out"
            stats = matrix.convert(
                source, output, item, plan["series"][item["accession"]]["platforms"]
            )
            stage = "inventory"
            files = {
                p: {"size_bytes": (output / p).stat().st_size, "sha256": sha(output / p)}
                for p in matrix.TABLES
            }
            record["free_bytes_after"] = shutil.disk_usage(scratch).free
            if record["free_bytes_after"] < reserve:
                raise ValueError("reserve")
            stage = "cleanup"
        record.update(status="verified", files=files, **stats)
    except matrix.ProjectionError as exc:
        record.update(failure_stage=stage, failure_type="projection", reason=exc.args[0])
    except Exception as exc:
        # Arrow and HTTP errors can contain raw fields and signed URLs.
        record.update(failure_stage=stage, failure_type=type(exc).__name__)
    record["elapsed_ms"] = round(1000 * (time.monotonic() - started))
    return record


def main():
    hosted()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--shard", required=True, choices=SHARDS)
    shard = cli.parse_args().shard
    plan = ms.plan()
    matrices = select(plan["objects"], shard)
    if not matrices:
        raise ValueError("empty_shard")
    verify_metadata(matrices, plan["hub_revision"])
    pa.set_cpu_count(2)
    root = Path(os.environ["RUNNER_TEMP"])
    rows = [run_one(s, plan, root) for s in matrices]
    print(
        json.dumps(
            {
                "schema_version": 1,
                "projection_profile": plan["projection_profile"],
                "shard": shard,
                "revision": os.environ["GITHUB_SHA"],
                "run_id": os.environ["GITHUB_RUN_ID"],
                "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
                "bronze_receipt_sha256": ms.BRONZE_SHA256,
                "registry_sha256": ms.REGISTRY_SHA256,
                "hub_revision": plan["hub_revision"],
                "tables": rows,
                "runtime": {
                    "python": sys.version.split()[0],
                    "pyarrow": pa.__version__,
                    "duckdb": duckdb.__version__,
                },
                "process_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "scientific_admission": False,
                "participant_publication": False,
            },
            allow_nan=False,
            sort_keys=True,
        )
    )
    return int(any(row["status"] != "verified" for row in rows))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        sys.exit("Methylation projection failed: " + type(exc).__name__)
