#!/usr/bin/env python3
"""Portable ordinary-file exports of the existing synthetic storage qualification.

This is a functional test with one writer, not production recovery or a benchmark.
The original qualifier and its retained runs are never modified.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

SOURCE_SHA256 = "8af1fc9aa1a11433455d164fe7b9ed2ebf90a6f116d2518bcee2963c34a5400c"
FIXTURE_SHA256 = "bb2b5d80a9c3dddd1b2d0d7a8b70d38bdee7e72e6232fbffa571188725b0cd94"
PYARROW_VERSION = "26.0.1"
CANDIDATES = (
    "jsonl_manifest",
    "duckdb_parquet_manifest",
    "pyiceberg_sqlite",
    "ducklake_local",
)
STATES = ("frozen", "current")
TABLES = ("assays", "qc")
DEFAULT_SOURCE = (
    Path(__file__).resolve().parent.parent / "storage-evolution-2026-12-18/qualify_storage.py"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_source(path):
    path = path.resolve(strict=True)
    require(file_sha(path) == SOURCE_SHA256, "original qualifier source pin differs")
    spec = importlib.util.spec_from_file_location("storage_phase_one", path)
    require(spec is not None and spec.loader is not None, "cannot import original qualifier")
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    require(source.digest(source.fixture()) == FIXTURE_SHA256, "original fixture identity differs")
    return source


def arrow():
    import pyarrow as pa
    import pyarrow.parquet as pq

    require(pa.__version__ == PYARROW_VERSION, "PyArrow version differs")
    return pa, pq


def table_schema(state, name):
    pa, _ = arrow()
    if name == "qc":
        fields = [("assay_id", pa.string()), ("qc_pass", pa.bool_())]
    else:
        fields = [(key, pa.string()) for key in ("assay_id", "participant_id", "disease", "tissue")]
        if state == "current":
            fields.append(("annotation", pa.string()))
    # These are ordinary nullable Arrow fields. The fixture's non-null values
    # are checked explicitly; a nullable boolean is never treated as false.
    return pa.schema(fields)


def schema_record(schema):
    return [
        {"name": field.name, "type": str(field.type), "nullable": field.nullable}
        for field in schema
    ]


def expected_rows(source, state):
    assays, qc = source.fixture()
    if state == "current":
        corrected = source.eligible(assays, qc)[0]
        assays.append(dict(source.NEW_A))
        qc.append(dict(source.NEW_Q))
        qc = [dict(row, qc_pass=False) if row["assay_id"] == corrected else row for row in qc]
        assays = [dict(row, annotation=None) for row in assays]
    return {"assays": assays, "qc": qc}


def check_rows(source, rows, state):
    require(set(rows) == set(TABLES), "table inventory differs")
    ordered = {}
    for name in TABLES:
        fields = table_schema(state, name).names
        for row in rows[name]:
            require(set(row) == set(fields), "row fields differ: " + name)
            for key, value in row.items():
                if key == "qc_pass":
                    valid = type(value) is bool
                elif key == "annotation":
                    valid = value is None or type(value) is str
                else:
                    valid = type(value) is str
                require(valid, "row value type differs: " + name + "." + key)
        ordered[name] = sorted(rows[name], key=lambda row: row["assay_id"])
    ids = source.eligible(ordered["assays"], ordered["qc"])
    expected = expected_rows(source, state)
    for name in TABLES:
        require(
            ordered[name] == sorted(expected[name], key=lambda row: row["assay_id"]),
            "complete row semantics differ: " + name,
        )
    summary = {
        "row_counts": {name: len(ordered[name]) for name in TABLES},
        "row_sha256": {name: source.digest(ordered[name]) for name in TABLES},
        "schemas": {name: schema_record(table_schema(state, name)) for name in TABLES},
        "eligibility": source.signature(ids),
    }
    return ordered, summary


def native_rows(source, candidate, root, result, state):
    """Thin state selection over the original helpers, with no second writer."""
    frozen_path = Path(result["freeze"])
    if candidate in ("jsonl_manifest", "duckdb_parquet_manifest"):
        path = frozen_path
        if state == "current":
            path = root / ("r3.json" if candidate == "jsonl_manifest" else "r2.json")
        manifest, rows = source.read_manifest(path)
        provenance = {"manifest": str(path), "manifest_sha256": file_sha(path)}
        if candidate == "duckdb_parquet_manifest" and state == "current":
            _, pq = arrow()
            annotation = root / "nullable-annotation.parquet"
            rows["assays"] = pq.read_table(annotation).to_pylist()
            provenance["schema_evolved_assays"] = {
                "path": str(annotation),
                "sha256": file_sha(annotation),
                "base_manifest_assays_not_used": True,
            }
        provenance["manifest_revision"] = manifest["revision"]
        return rows, provenance
    frozen = json.loads(frozen_path.read_text())
    if candidate == "pyiceberg_sqlite":
        from pyiceberg.catalog import load_catalog

        catalog = load_catalog(
            "qualification", type="sql", uri=frozen["catalog_uri"], warehouse=frozen["warehouse"]
        )
        rows, tables = {}, {}
        try:
            for name in TABLES:
                table = catalog.load_table("research." + name)
                old = frozen["tables"][name]
                require(str(table.metadata.table_uuid) == old["uuid"], "Iceberg table UUID differs")
                snapshot = (
                    old["snapshot_id"]
                    if state == "frozen"
                    else table.current_snapshot().snapshot_id
                )
                schema_id = (
                    old["schema_id"] if state == "frozen" else table.metadata.current_schema_id
                )
                schema = table.schemas()[schema_id]
                columns = schema.column_names
                require(columns == table_schema(state, name).names, "Iceberg source schema differs")
                metadata_location = table.metadata_location
                if state == "frozen":
                    require(
                        table.snapshot_by_id(snapshot).schema_id == schema_id,
                        "Iceberg frozen snapshot schema differs",
                    )
                    rows[name] = (
                        table.scan(snapshot_id=snapshot, selected_fields=tuple(columns))
                        .to_arrow()
                        .to_pylist()
                    )
                else:
                    # A schema-only commit need not create a data snapshot.
                    # Explicit snapshot scans use that snapshot's older schema;
                    # the original helper's current read includes the new field.
                    rows[name] = source.ice_rows(table)
                table.refresh()
                require(
                    table.metadata_location == metadata_location, "Iceberg head changed during read"
                )
                tables[name] = {
                    "uuid": str(table.metadata.table_uuid),
                    "snapshot_id": snapshot,
                    "schema_id": schema_id,
                    "selected_columns": columns,
                    "metadata_location": metadata_location,
                }
        finally:
            catalog.engine.dispose()
        return rows, {"catalog_uri": frozen["catalog_uri"], "tables": tables}
    connection = source.lake_connect(frozen)
    try:
        version = (
            frozen["snapshot_id"]
            if state == "frozen"
            else connection.execute("SELECT max(snapshot_id) FROM lake.snapshots()").fetchall()[0][
                0
            ]
        )
        rows = {name: source.lake_rows(connection, name, version) for name in TABLES}
    finally:
        connection.close()
    return rows, {"catalog_path": frozen["catalog_path"], "snapshot_id": version}


def export_rows(source, rows, directory, candidate, state, source_record, verifier_sha256):
    pa, pq = arrow()
    ordered, summary = check_rows(source, rows, state)
    directory.mkdir(parents=True, exist_ok=False)
    tables = {}
    for name in TABLES:
        path = directory / (name + ".parquet")
        pq.write_table(pa.Table.from_pylist(ordered[name], schema=table_schema(state, name)), path)
        tables[name] = {
            "path": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": file_sha(path),
            "row_count": summary["row_counts"][name],
            "row_sha256": summary["row_sha256"][name],
            "schema": summary["schemas"][name],
        }
    manifest = {
        "schema_version": 1,
        "candidate": candidate,
        "state": state,
        "format": "parquet",
        "pyarrow_version": PYARROW_VERSION,
        "verifier_sha256": verifier_sha256,
        "source": source_record,
        "source_sha256": source.digest(source_record),
        "tables": tables,
        "eligibility": summary["eligibility"],
    }
    path = directory / "manifest.json"
    path.write_bytes(source.encoded(manifest) + b"\n")
    return path, summary


def read_export(source, args):
    """Read ordinary files only; never attach or locate a native catalogue."""
    require(file_sha(Path(__file__).resolve()) == args.verifier_sha256, "verifier pin differs")
    require(args.read.is_file() and not args.read.is_symlink(), "missing or linked export manifest")
    require(file_sha(args.read) == args.manifest_sha256, "export manifest pin differs")
    manifest = json.loads(args.read.read_text())
    require(
        manifest["schema_version"] == 1 and manifest["format"] == "parquet", "export format differs"
    )
    require(
        manifest["candidate"] == args.candidate and manifest["state"] == args.state,
        "export state differs",
    )
    require(manifest["verifier_sha256"] == args.verifier_sha256, "manifest verifier pin differs")
    require(manifest["pyarrow_version"] == PYARROW_VERSION, "manifest PyArrow pin differs")
    provenance = manifest["source"]
    require(
        source.digest(provenance) == manifest["source_sha256"] == args.source_sha256,
        "source record pin differs",
    )
    require(provenance["qualifier_sha256"] == SOURCE_SHA256, "source qualifier identity differs")
    require(provenance["fixture_sha256"] == FIXTURE_SHA256, "source fixture identity differs")
    require(
        provenance["candidate"] == args.candidate and provenance["state"] == args.state,
        "source state differs",
    )
    if args.unavailable_native_root is not None:
        require(
            not args.unavailable_native_root.exists(), "generated native source is still available"
        )
        require(
            provenance["native_root"] == str(args.unavailable_native_root),
            "unavailable native root differs from source record",
        )
    _, pq = arrow()
    require(set(manifest["tables"]) == set(TABLES), "export table inventory differs")
    rows = {}
    for name in TABLES:
        item = manifest["tables"][name]
        require(item["path"] == name + ".parquet", "export part path differs")
        path = args.read.parent / item["path"]
        require(path.is_file() and not path.is_symlink(), "missing or linked export part")
        require(
            path.stat().st_size == item["size_bytes"] and file_sha(path) == item["sha256"],
            "export part checksum differs",
        )
        table = pq.read_table(path)
        # Check physical types and nullability before any conversion or cast.
        expected_schema = table_schema(args.state, name)
        require(
            table.schema.equals(expected_schema, check_metadata=True), "export Arrow schema differs"
        )
        require(item["schema"] == schema_record(expected_schema), "manifest schema differs")
        rows[name] = table.to_pylist()
    _, summary = check_rows(source, rows, args.state)
    require(summary == provenance["expected_rows"], "source row identity differs")
    require(manifest["eligibility"] == summary["eligibility"], "manifest eligibility differs")
    for name in TABLES:
        item = manifest["tables"][name]
        require(item["row_count"] == summary["row_counts"][name], "manifest row count differs")
        require(item["row_sha256"] == summary["row_sha256"][name], "manifest row identity differs")
    return {
        "status": "pass",
        "candidate": args.candidate,
        "state": args.state,
        "source_sha256": args.source_sha256,
        "summary": summary,
        "native_source_unavailable": args.unavailable_native_root is not None,
    }


def reader_command(source_path, manifest, pins, native_root):
    return [
        sys.executable,
        "-B",
        str(Path(__file__).resolve()),
        "--source-qualifier",
        str(source_path),
        "--read",
        str(manifest),
        "--manifest-sha256",
        pins["manifest_sha256"],
        "--verifier-sha256",
        pins["verifier_sha256"],
        "--source-sha256",
        pins["source_sha256"],
        "--candidate",
        pins["candidate"],
        "--state",
        pins["state"],
        "--unavailable-native-root",
        str(native_root),
    ]


def subprocess_read(command, environment):
    started = time.perf_counter()
    result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=60)
    return result, round(time.perf_counter() - started, 6)


def adverse_controls(source, output, exported, source_path, native_root, environment):
    """Mutate disposable copies, including recomputed manifest and file hashes."""
    pa, pq = arrow()
    folder = output / "controls"
    folder.mkdir()
    original = exported["duckdb_parquet_manifest"]["frozen"]
    current = exported["duckdb_parquet_manifest"]["current"]
    records = []

    def receive(name, command, expected_message):
        result, elapsed = subprocess_read(command, environment)
        passed = result.returncode != 0 and expected_message in result.stderr and not result.stdout
        records.append(
            {
                "name": name,
                "command": command,
                "expected_error": expected_message,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "wall_seconds": elapsed,
                "passed": passed,
            }
        )
        (folder / "receipt.json").write_text(json.dumps(records, indent=2) + "\n")
        require(passed, "adverse control failed: " + name)

    def copied(name, selected=current):
        destination = folder / name
        shutil.copytree(Path(selected["manifest"]).parent, destination)
        return destination, copy.deepcopy(selected)

    def rewritten(directory, pins, table_name=None):
        path = directory / "manifest.json"
        manifest = json.loads(path.read_text())
        if table_name is not None:
            part = directory / (table_name + ".parquet")
            table = pq.read_table(part)
            rows = sorted(table.to_pylist(), key=lambda row: row["assay_id"])
            manifest["tables"][table_name].update(
                size_bytes=part.stat().st_size,
                sha256=file_sha(part),
                row_count=len(rows),
                row_sha256=source.digest(rows),
                schema=schema_record(table.schema),
            )
        path.write_bytes(source.encoded(manifest) + b"\n")
        pins["manifest_sha256"] = file_sha(path)
        return reader_command(source_path, path, pins, native_root)

    for name, operation, message in (
        ("corrupt_part", "corrupt", "export part checksum differs"),
        ("missing_part", "missing", "missing or linked export part"),
        ("swapped_frozen_qc_rehashed", "swap", "incoherent assay/QC key sets"),
        ("participant_change_rehashed", "participant", "complete row semantics differ"),
        ("duplicate_id_rehashed", "duplicate", "duplicate assay key"),
        ("null_boolean_rehashed", "null_bool", "row value type differs"),
        ("string_boolean_rehashed", "string_bool", "export Arrow schema differs"),
        ("annotation_null_type_rehashed", "null_type", "export Arrow schema differs"),
        ("annotation_value_rehashed", "annotation", "complete row semantics differ"),
    ):
        directory, pins = copied(name)
        table_name = (
            "qc"
            if operation in ("corrupt", "missing", "swap", "null_bool", "string_bool")
            else "assays"
        )
        part = directory / (table_name + ".parquet")
        if operation == "corrupt":
            raw = bytearray(part.read_bytes())
            raw[len(raw) // 2] ^= 1
            part.write_bytes(raw)
        elif operation == "missing":
            part.unlink()
        elif operation == "swap":
            shutil.copyfile(Path(original["manifest"]).parent / "qc.parquet", part)
        else:
            table = pq.read_table(part)
            rows = table.to_pylist()
            schema = table.schema
            if operation == "participant":
                rows[0]["participant_id"] = "SYNTHETIC_WRONG_PARTICIPANT"
            elif operation == "duplicate":
                rows[1]["assay_id"] = rows[0]["assay_id"]
            elif operation == "null_bool":
                rows[0]["qc_pass"] = None
            elif operation == "string_bool":
                rows = [dict(row, qc_pass=str(row["qc_pass"]).lower()) for row in rows]
                schema = pa.schema([("assay_id", pa.string()), ("qc_pass", pa.string())])
            elif operation == "null_type":
                schema = schema.set(
                    schema.get_field_index("annotation"), pa.field("annotation", pa.null())
                )
            elif operation == "annotation":
                rows[0]["annotation"] = "SYNTHETIC_UNEXPECTED_ANNOTATION"
            pq.write_table(pa.Table.from_pylist(rows, schema=schema), part)
        if operation in ("corrupt", "missing"):
            command = reader_command(source_path, directory / "manifest.json", pins, native_root)
        else:
            command = rewritten(directory, pins, table_name)
        receive(name, command, message)

    directory, pins = copied("changed_source_identity_rehashed")
    path = directory / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest["source"]["qualifier_sha256"] = "f" * 64
    manifest["source_sha256"] = source.digest(manifest["source"])
    pins["source_sha256"] = manifest["source_sha256"]
    path.write_bytes(source.encoded(manifest) + b"\n")
    receive(
        "changed_source_identity_rehashed",
        rewritten(directory, pins),
        "source qualifier identity differs",
    )

    valid = reader_command(source_path, Path(current["manifest"]), current, native_root)
    for name, option, value, message in (
        ("wrong_manifest_pin", "--manifest-sha256", "f" * 64, "export manifest pin differs"),
        ("wrong_verifier_pin", "--verifier-sha256", "f" * 64, "verifier pin differs"),
        ("wrong_source_pin", "--source-sha256", "f" * 64, "source record pin differs"),
        ("wrong_state", "--state", "frozen", "export state differs"),
    ):
        command = list(valid)
        command[command.index(option) + 1] = value
        receive(name, command, message)
    missing = list(valid)
    index = missing.index("--manifest-sha256")
    del missing[index : index + 2]
    receive("missing_manifest_pin", missing, "read requires")
    optimized = list(valid)
    optimized.insert(1, "-O")
    receive("optimized_reader", optimized, "requires enabled assertions")
    before = file_sha(output / "source-receipt.json")
    receive(
        "existing_output",
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--output",
            str(output),
            "--source-qualifier",
            str(source_path),
        ],
        "output directory already exists",
    )
    require(file_sha(output / "source-receipt.json") == before, "existing source receipt changed")
    return records


def generate(source, source_path, output):
    require(not output.exists(), "output directory already exists")
    environment = source.verify_environment()
    source.verify_extension(environment)
    arrow()
    output.mkdir(parents=True, exist_ok=False)
    native_root = output / "native"
    parked = output / "native-unavailable"
    native_root.mkdir()
    exports = output / "exports"
    relocated = output / "relocated-exports"
    verifier = file_sha(Path(__file__).resolve())
    receipt = {
        "scope": "single-writer synthetic typed export and relocated replay; not production recovery or performance qualification",
        "status": "running",
        "qualifier_sha256": SOURCE_SHA256,
        "verifier_sha256": verifier,
        "environment_sha256": environment["environment_sha256"],
        "fixture_sha256": FIXTURE_SHA256,
        "results": {},
        "source_records": {},
        "limitations": [
            "Only the existing synthetic assay/QC fixture; no molecular arrays, rights or scientific admission.",
            "Native data is read before its generated paths are temporarily moved; only ordinary exported files are relocated.",
            "No native catalogue relocation/rebuild, snapshot expiry, garbage collection, compaction or process-kill recovery.",
            "Wall times include setup/validation where stated; no performance or storage ranking.",
            "Source, manifest and verifier pins are supplied by the caller; this is not an arbitrary-input security service.",
        ],
    }
    exported = {}
    try:
        for candidate in CANDIDATES:
            root = native_root / candidate
            root.mkdir()
            started = time.perf_counter()
            if candidate == "jsonl_manifest":
                result = source.run_files(root, "jsonl")
            elif candidate == "duckdb_parquet_manifest":
                result = source.run_files(root, "parquet")
            elif candidate == "pyiceberg_sqlite":
                result = source.run_iceberg(root)
            else:
                result = source.run_ducklake(root)
            require(result["status"] == "pass", "original fixture did not pass")
            receipt["results"][candidate] = {
                "native_fixture": result,
                "native_fixture_wall_seconds": round(time.perf_counter() - started, 6),
                "states": {},
            }
            exported[candidate] = {}
            receipt["source_records"][candidate] = {}
            for state in STATES:
                started = time.perf_counter()
                rows, native = native_rows(source, candidate, root, result, state)
                read_seconds = round(time.perf_counter() - started, 6)
                _, expected = check_rows(source, rows, state)
                source_record = {
                    "qualifier_sha256": SOURCE_SHA256,
                    "environment_sha256": environment["environment_sha256"],
                    "requirements_sha256": environment["requirements_sha256"],
                    "fixture_sha256": FIXTURE_SHA256,
                    "candidate": candidate,
                    "state": state,
                    "native_root": str(native_root),
                    "native_state": native,
                    "expected_rows": expected,
                }
                started = time.perf_counter()
                manifest, summary = export_rows(
                    source,
                    rows,
                    exports / candidate / state,
                    candidate,
                    state,
                    source_record,
                    verifier,
                )
                pins = {
                    "manifest": str(manifest),
                    "manifest_sha256": file_sha(manifest),
                    "verifier_sha256": verifier,
                    "source_sha256": source.digest(source_record),
                    "candidate": candidate,
                    "state": state,
                }
                exported[candidate][state] = pins
                receipt["source_records"][candidate][state] = source_record
                receipt["results"][candidate]["states"][state] = {
                    "native_read_wall_seconds": read_seconds,
                    "export_wall_seconds": round(time.perf_counter() - started, 6),
                    "pins": pins,
                    "summary": summary,
                }
        source_receipt = output / "source-receipt.json"
        source_receipt.write_bytes(source.encoded(receipt["source_records"]) + b"\n")
        receipt["source_receipt_sha256"] = file_sha(source_receipt)
        exports.rename(relocated)
        native_root.rename(parked)
        require(not native_root.exists(), "generated native paths did not become unavailable")
        subprocess_environment = dict(os.environ)
        subprocess_environment["RV_STORAGE_EXTENSION_DIRECTORY"] = str(output / "missing-extension")
        require(
            not Path(subprocess_environment["RV_STORAGE_EXTENSION_DIRECTORY"]).exists(),
            "extension negative path exists",
        )
        receipt["fresh_process_environment_override"] = {
            "RV_STORAGE_EXTENSION_DIRECTORY": subprocess_environment[
                "RV_STORAGE_EXTENSION_DIRECTORY"
            ]
        }
        for candidate in CANDIDATES:
            for state in STATES:
                pins = exported[candidate][state]
                path = relocated / candidate / state / "manifest.json"
                pins["manifest"] = str(path)
                command = reader_command(source_path, path, pins, native_root)
                completed, elapsed = subprocess_read(command, subprocess_environment)
                record = receipt["results"][candidate]["states"][state]
                record["fresh_process"] = {
                    "command": command,
                    "wall_seconds": elapsed,
                    "returncode": completed.returncode,
                    "stdout": completed.stdout,
                    "stderr": completed.stderr,
                }
                require(completed.returncode == 0, "relocated fresh-process read failed")
                observed = json.loads(completed.stdout)
                require(observed["summary"] == record["summary"], "fresh reader semantics differ")
                require(
                    observed["native_source_unavailable"] is True,
                    "fresh reader did not check source absence",
                )
        receipt["controls"] = adverse_controls(
            source, output, exported, source_path, native_root, subprocess_environment
        )
        receipt["status"] = "pass"
    except Exception as error:
        receipt["status"] = "failed"
        receipt["failure"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    finally:
        if parked.exists():
            try:
                require(
                    not native_root.exists(),
                    "cannot restore generated native source over another path",
                )
                parked.rename(native_root)
                receipt["generated_native_sources_restored"] = True
            except Exception as error:
                receipt["status"] = "failed"
                receipt["restore_failure"] = {
                    "type": type(error).__name__,
                    "message": str(error),
                }
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"status": receipt["status"], "receipt": str(output / "receipt.json")}))
    return 0 if receipt["status"] == "pass" else 1


def main():
    if not __debug__:
        raise RuntimeError("qualification requires enabled assertions; remove -O/PYTHONOPTIMIZE")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--read", type=Path)
    parser.add_argument("--source-qualifier", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--manifest-sha256")
    parser.add_argument("--verifier-sha256")
    parser.add_argument("--source-sha256")
    parser.add_argument("--candidate", choices=CANDIDATES)
    parser.add_argument("--state", choices=STATES)
    parser.add_argument("--unavailable-native-root", type=Path)
    args = parser.parse_args()
    pins = (
        args.manifest_sha256,
        args.verifier_sha256,
        args.source_sha256,
        args.candidate,
        args.state,
    )
    if args.read and not all(pins):
        parser.error("read requires manifest/verifier/source pins, candidate and state")
    if args.output and (any(pins) or args.unavailable_native_root is not None):
        parser.error("read pins and source-absence check cannot be combined with output")
    source_path = args.source_qualifier.resolve(strict=True)
    source = load_source(source_path)
    if args.read:
        print(json.dumps(read_export(source, args)))
        return 0
    return generate(source, source_path, args.output.resolve())


if __name__ == "__main__":
    sys.exit(main())
