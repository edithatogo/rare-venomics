"""Read-only hosted conversion of reviewed public numerical tables in runner scratch."""

from __future__ import annotations

import argparse
import json
import os
import resource
import shutil
import sys
import tempfile
import time
from pathlib import Path

import duckdb
import matrix
import public_projection
import pyarrow as pa
from inspect_tables import fetch, hosted, ms, sha, verify_metadata

SHARDS = ("primary", "additional", "core", "large-beta", "large-signal", "large-series")


def select(objects, shard):
    return [s for s in objects if s["format"] == "array_matrix" and s["profile"]["shard"] == shard]


# Preserve only fixed, useful dispositions. Never include raw exception text.
REASONS = frozenset(
    """
    channel_count channel_order ambiguous_count header_width incomplete_groups
    blank_header repeated_header group_width ambiguous_header duplicate_probe
    row_too_long probe_key nonfinite_value beta_domain detection_domain header_size
    expanded_bound row_width parse expanded_identity source_column_coverage
    join_cardinality compressed_identity empty_matrix
""".split()
) | {f"missing_marker_{i}" for i in range(12)}


def failed(item):
    return {
        "status": "failed",
        "source_sha256": item["sha256"],
        "source_bytes": item["size_bytes"],
        "filename": item["filename"],
        "publication_verified": False,
        "scientific_admission": False,
    }


def preflight(output, plan, item, stats, files):
    """A public hold does not erase evidence for a valid technical conversion."""
    try:
        check = public_projection.check(output, plan, item, stats)
        notice = Path(__file__).with_name("NOTICE.md")
        result = {
            "status": "verified",
            "query": check["query"],
            "files": check["files"]
            | {"NOTICE.md": {"sha256": sha(notice), "size_bytes": notice.stat().st_size}},
        }
        ms.validate_preflight(result, stats, files)
        return result
    except Exception:
        return {"status": "held"}


def run_one(item, plan, root):
    started = time.monotonic()
    record = failed(item)
    stage = "space"
    try:
        with tempfile.TemporaryDirectory(dir=root) as folder:
            scratch = Path(folder)
            reserve = ms.RESERVE
            free = shutil.disk_usage(scratch).free
            record["free_bytes_before"] = free
            if free < reserve + 3 * item["size_bytes"]:
                raise ValueError("reserve")
            source = scratch / "matrix.gz"
            stage = "download"
            record["attempts"] = fetch(item, plan["hub_revision"], source)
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
            if item["sha256"] == ms.PUBLIC_SOURCE:
                stats["public_preflight"] = preflight(output, plan, item, stats, files)
            record["free_bytes_after"] = shutil.disk_usage(scratch).free
            if record["free_bytes_after"] < reserve:
                raise ValueError("reserve")
            stage = "cleanup"
        stage = "receipt"
        verified = dict(
            record,
            status="verified",
            files=files,
            elapsed_ms=round(1000 * (time.monotonic() - started)),
            **stats,
        )
        ms.validate_conversion(item, verified)
        return verified
    except matrix.ProjectionError as exc:
        code = exc.args[0] if exc.args else None
        reason = code if type(code) is str and code in REASONS else "validation"
        record.update(failure_stage=stage, failure_type="projection", reason=reason)
    except (MemoryError, duckdb.OutOfMemoryException):
        record.update(failure_stage=stage, failure_type="memory")
    except OSError:
        record.update(failure_stage=stage, failure_type="io")
    except Exception:
        record.update(failure_stage=stage, failure_type="technical")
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
    try:
        verify_metadata(matrices, plan["hub_revision"])
    except Exception:
        rows = [
            dict(failed(s), failure_stage="metadata", failure_type="technical") for s in matrices
        ]
    else:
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
