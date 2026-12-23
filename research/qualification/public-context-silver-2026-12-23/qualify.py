"""Prepare typed, source-linked public population and SEIFA context on GitHub Actions."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HUB = "edithatogo/digitalequity-public-data"
REVISION = "0e3afd440712aeb7a9f2091f8e4ed07abf3caceb"
MANIFEST_BLOB = "ee39bdaa45e6729ee41fdd1ce342f4a9a7eeb5b5"
MEASURE = "distribution_of_area_scores_not_individual_disadvantage"
INPUTS = {
    "population": (
        "geography/national/sa3_meshblock_population_2021.csv",
        7701,
        "ccdd7978011702a56e98a8ce17cd2caff2760c1c9471cf8d25e166a1a3ade7f5",
    ),
    "seifa": (
        "seifa/national/seifa_profiles.csv",
        54684,
        "b86edc03ea3e64331442f8a0eb2b6165d20e12413ecefa7175025d196be8b28b",
    ),
}
POP_HEADER = ("sa3_code_2021", "mesh_block_count", "persons_2021", "dwellings_2021")
POP_TYPES = {
    "geography_code": "string",
    "geography_vintage": "string",
    "population_reference_year": "int64",
    "geography_type": "string",
    **{name: "int64" for name in POP_HEADER[1:]},
}
SEIFA_TYPES = {
    "geography_code": "string",
    "geography_name": "string",
    "geography_vintage": "string",
    "population_reference_year": "int64",
    "included_population": "int64",
    "excluded_population": "int64",
    "total_population_in_source": "int64",
    "included_population_fraction": "float64",
    "population_in_sa1_irsd_below_900": "int64",
    "share_below_900_in_included_population": "float64",
    "status": "string",
    "measure_type": "string",
    "geography_type": "string",
}
TYPES = {"population": POP_TYPES, "seifa": SEIFA_TYPES}
NULLABLE = {
    "included_population_fraction",
    "share_below_900_in_included_population",
}


def integer(value):
    if not re.fullmatch(r"[0-9]+", value) or int(value) >= 2**63:
        raise ValueError("expected nonnegative int64")
    return int(value)


def fraction(value):
    if value == "":
        return None
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 1:
        raise ValueError("expected finite fraction in [0, 1]")
    return number


def check_fraction(actual, numerator, denominator):
    if denominator == 0:
        if actual is not None:
            raise ValueError("undefined fraction must remain null")
    elif actual is None or not math.isclose(
        actual, numerator / denominator, rel_tol=1e-12, abs_tol=1e-12
    ):
        raise ValueError("fraction differs from published source counts")


def normalize(table, raw):
    """Normalize one known source schema without combining denominators."""
    if table not in TYPES:
        raise ValueError("unsupported context table")
    header = POP_HEADER if table == "population" else tuple(SEIFA_TYPES)
    records = csv.reader(io.StringIO(raw.decode("utf-8")), strict=True)
    if tuple(next(records, ())) != header:
        raise ValueError("source header differs")
    rows = []
    seen = set()
    for fields in records:
        if len(fields) != len(header):
            raise ValueError("source row width differs")
        values = dict(zip(header, fields, strict=True))
        code = fields[0]
        if not re.fullmatch(r"[1-9][0-9]{4}", code) or code.endswith("0000") or code in seen:
            raise ValueError("invalid or duplicate SA3 code")
        seen.add(code)
        if table == "population":
            row = {
                "geography_code": code,
                "geography_vintage": "ASGS2021",
                "population_reference_year": 2021,
                "geography_type": "SA3",
                **{name: integer(values[name]) for name in POP_HEADER[1:]},
            }
        else:
            row = {
                name: (
                    integer(values[name]) if kind == "int64"
                    else fraction(values[name]) if kind == "float64"
                    else values[name]
                )
                for name, kind in SEIFA_TYPES.items()
            }
            if (
                row["geography_vintage"] != "ASGS2021"
                or row["population_reference_year"] != 2021
                or row["geography_type"] != "SA3"
                or row["measure_type"] != MEASURE
                or not row["geography_name"].strip()
            ):
                raise ValueError("source geography, vintage or measure differs")
            included = row["included_population"]
            excluded = row["excluded_population"]
            total = row["total_population_in_source"]
            lower = row["population_in_sa1_irsd_below_900"]
            if included + excluded != total or lower > included:
                raise ValueError("SEIFA source counts are inconsistent")
            if row["status"] != ("observed" if included else "no_scored_population"):
                raise ValueError("SEIFA source status differs")
            check_fraction(row["included_population_fraction"], included, total)
            check_fraction(row["share_below_900_in_included_population"], lower, included)
        rows.append(row)
    if not rows:
        raise ValueError("empty source table")
    return sorted(rows, key=lambda row: row["geography_code"])


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def hosted_output(output):
    """Bind actual execution to the exact GitHub Actions checkout."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise ValueError("actual source qualification requires GitHub Actions")
    runner = Path(os.environ["RUNNER_TEMP"]).resolve()
    output = output.resolve()
    if runner not in output.parents or output.exists():
        raise ValueError("output must be fresh beneath RUNNER_TEMP")
    revision = os.environ["GITHUB_SHA"]
    head = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True, timeout=30,
    ).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or head != revision:
        raise ValueError("checkout is not the exact hosted source revision")
    return runner, output, revision


def generate(output):
    """Read only the two fixed public objects; prepare local-to-runner Parquet evidence."""
    runner, output, revision = hosted_output(output)

    # Existing official Hub client; no credentials or second publication route.
    sys.path.insert(0, str(ROOT / "tools/hf-release"))
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq

    if (pa.__version__, duckdb.__version__) != ("26.0.1", "2.0.1"):
        raise ValueError("unexpected Arrow/DuckDB runtime")

    with tempfile.TemporaryDirectory(dir=runner) as cache:
        os.environ["HF_HOME"] = cache
        from publisher import public_download

        prepared = {}
        for name, (source, size, digest) in INPUTS.items():
            path = public_download(HUB, source, REVISION)
            with path.open("rb") as stream:
                raw = stream.read(size + 1)
            if len(raw) != size or sha256(raw) != digest:
                raise ValueError("public source bytes differ from immutable pin")
            prepared[name] = normalize(name, raw)

    if len(prepared["population"]) != 340:
        raise ValueError("population source spatial SA3 support differs")
    output.mkdir(parents=True, exist_ok=False)
    observations = {}
    with duckdb.connect() as db:
        for name, rows in prepared.items():
            fields = TYPES[name]
            schema = pa.schema([
                pa.field(col, pa.type_for_alias(kind), nullable=col in NULLABLE)
                for col, kind in fields.items()
            ])
            path = output / f"{name}.parquet"
            pq.write_table(pa.Table.from_pylist(rows, schema), path, compression="zstd")
            restored = pq.read_table(path)
            if restored.schema != schema or restored.to_pylist() != rows:
                raise ValueError("typed Silver round trip changed source rows")
            actual = db.read_parquet(str(path)).order("geography_code").fetchall()
            if actual != [tuple(row[col] for col in fields) for row in rows]:
                raise ValueError("DuckDB readback changed source rows")
            source, size, digest = INPUTS[name]
            observations[name] = {
                "source_path": source,
                "source_bytes": size,
                "source_sha256": digest,
                "rows": len(rows),
                "column_types": fields,
                "nullable_columns": [col for col in fields if col in NULLABLE],
                "output": path.name,
                "output_bytes": path.stat().st_size,
                "output_sha256": sha256(path.read_bytes()),
            }

    receipt = {
        "schema_version": 1,
        "scope": "public_derived_area_context_only",
        "source_repository": HUB,
        "hub_revision": REVISION,
        "producer_manifest_git_blob": MANIFEST_BLOB,
        "source_revision": revision,
        "adapter_sha256": sha256(Path(__file__).read_bytes()),
        "runtime": {"pyarrow": pa.__version__, "duckdb": duckdb.__version__},
        "license": "CC BY 4.0 with ABS attribution and source-specific exceptions",
        "attribution": "Australian Bureau of Statistics; Digital Equity derived public tables.",
        "terms": "https://www.abs.gov.au/website-privacy-copyright-and-disclaimer",
        "tables": observations,
        "geography_vintage": "ASGS2021",
        "population_reference_year": 2021,
        "different_denominator_support_preserved": True,
        "joined_tables": False,
        "current_erp_or_clinical_denominator": False,
        "publication_verified": False,
        "scientific_admission": False,
    }
    with (output / "normalization.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return receipt


def summarize_rows(table, rows):
    """Summarize source support only; never join incompatible population denominators."""
    if table not in TYPES or not rows:
        raise ValueError("expected a nonempty supported context table")
    counts = [
        col for col, kind in TYPES[table].items()
        if kind == "int64" and col != "population_reference_year"
    ]
    fractions = [col for col in TYPES[table] if col in NULLABLE]
    totals = dict.fromkeys(counts, 0)
    zeros = dict.fromkeys(counts, 0)
    nulls = dict.fromkeys(fractions, 0)
    seen = set()
    for row in rows:
        if set(row) != set(TYPES[table]):
            raise ValueError("summary row schema differs")
        code = row["geography_code"]
        if (
            not isinstance(code, str) or not re.fullmatch(r"[1-9][0-9]{4}", code)
            or code.endswith("0000") or code in seen
            or row["geography_vintage"] != "ASGS2021"
            or row["population_reference_year"] != 2021
            or row["geography_type"] != "SA3"
        ):
            raise ValueError("summary geography grain differs")
        seen.add(code)
        for col in counts:
            value = row[col]
            if type(value) is not int or not 0 <= value < 2**63:
                raise ValueError("summary count is not a nonnegative integer")
            totals[col] += value
            zeros[col] += int(value == 0)
        for col in fractions:
            nulls[col] += int(row[col] is None)
    return {
        "rows": len(rows),
        "source_totals": totals,
        "observed_zero_counts": zeros,
        "null_fractions": nulls,
    }


def read_bounded(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing regular artifact file")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if not 0 < len(raw) <= limit:
        raise ValueError("artifact exceeds bound or is empty")
    return raw


def summarize(input_dir, output, expected_receipt_sha):
    """Receive the same-run sealed typed tables and emit an engineering-only summary."""
    runner, output, revision = hosted_output(output)
    if input_dir.is_symlink():
        raise ValueError("input directory must not be a symlink")
    input_dir = input_dir.resolve()
    if runner not in input_dir.parents or not input_dir.is_dir():
        raise ValueError("input directory must be beneath RUNNER_TEMP")
    expected_names = {"normalization.json", "population.parquet", "seifa.parquet"}
    if {item.name for item in input_dir.iterdir()} != expected_names:
        raise ValueError("unexpected normalization artifact inventory")
    raw = read_bounded(input_dir / "normalization.json", 65536)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_receipt_sha) or sha256(raw) != expected_receipt_sha:
        raise ValueError("producer receipt identity differs")
    receipt = json.loads(raw)
    required = {
        "schema_version": 1,
        "scope": "public_derived_area_context_only",
        "source_repository": HUB,
        "hub_revision": REVISION,
        "producer_manifest_git_blob": MANIFEST_BLOB,
        "source_revision": revision,
        "adapter_sha256": sha256(Path(__file__).read_bytes()),
        "runtime": {"pyarrow": "26.0.1", "duckdb": "2.0.1"},
        "geography_vintage": "ASGS2021",
        "population_reference_year": 2021,
        "different_denominator_support_preserved": True,
        "joined_tables": False,
        "current_erp_or_clinical_denominator": False,
        "publication_verified": False,
        "scientific_admission": False,
    }
    for key, value in required.items():
        if type(receipt.get(key)) is not type(value) or receipt[key] != value:
            raise ValueError(f"producer contract differs: {key}")
    if set(receipt["tables"]) != set(INPUTS):
        raise ValueError("producer table inventory differs")

    import pyarrow as pa
    import pyarrow.parquet as pq

    if pa.__version__ != "26.0.1":
        raise ValueError("unexpected Arrow runtime")
    summaries = {}
    for name, (source, size, digest) in INPUTS.items():
        observed = receipt["tables"][name]
        fields = TYPES[name]
        nullable = [col for col in fields if col in NULLABLE]
        if any(observed.get(k) != v for k, v in {
            "source_path": source,
            "source_bytes": size,
            "source_sha256": digest,
            "column_types": fields,
            "nullable_columns": nullable,
            "output": f"{name}.parquet",
        }.items()):
            raise ValueError("producer table contract differs")
        # ponytail: these fixed public area tables are small; no generic loader.
        data = read_bounded(input_dir / f"{name}.parquet", 1024 * 1024)
        if len(data) != observed["output_bytes"] or sha256(data) != observed["output_sha256"]:
            raise ValueError("producer table bytes differ")
        schema = pa.schema([
            pa.field(col, pa.type_for_alias(kind), nullable=col in NULLABLE)
            for col, kind in fields.items()
        ])
        table = pq.read_table(pa.BufferReader(data))
        if table.schema != schema or table.num_rows != observed["rows"]:
            raise ValueError("producer table schema or row count differs")
        summaries[name] = summarize_rows(name, table.to_pylist())
        summaries[name]["input_sha256"] = observed["output_sha256"]
    if summaries["population"]["rows"] != 340:
        raise ValueError("population spatial support differs")

    result = {
        "schema_version": 1,
        "scope": "engineering_source_support_summary",
        "source_revision": revision,
        "source_repository": HUB,
        "hub_revision": REVISION,
        "producer_receipt_sha256": expected_receipt_sha,
        "run_id": os.environ["GITHUB_RUN_ID"],
        "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
        "geography_vintage": "ASGS2021",
        "population_reference_year": 2021,
        "tables": summaries,
        "joined_tables": False,
        "clinical_rate_calculated": False,
        "scientific_admission": False,
        "publication_verified": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    with (output / "source-support-summary.json").open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--input-dir", type=Path)
    parser.add_argument("--receipt-sha256")
    args = parser.parse_args()
    if (args.input_dir is None) != (args.receipt_sha256 is None):
        parser.error("--input-dir and --receipt-sha256 must be supplied together")
    result = (
        generate(args.output_dir) if args.input_dir is None
        else summarize(args.input_dir, args.output_dir, args.receipt_sha256)
    )
    print(json.dumps(result, indent=2, allow_nan=False))
