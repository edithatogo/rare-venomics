#!/usr/bin/env python3
"""Single-writer synthetic storage comparison; no publication or scientific admission.

This is an existing-style file/manifest analogue, not a benchmark of repository code.
Optional libraries are used only in this standalone qualification environment.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify_environment():
    """Check the frozen local experiment inputs before running any qualification."""
    environment_path = ROOT / "environment.json"
    expected = json.loads(environment_path.read_text())
    actual_python = ".".join(str(part) for part in sys.version_info[:3])
    if actual_python != expected["python_version"]:
        raise RuntimeError(f"Python pin mismatch: {actual_python} != {expected['python_version']}")
    requirements = ROOT / expected["requirements_file"]
    if hashlib.sha256(requirements.read_bytes()).hexdigest() != expected["requirements_sha256"]:
        raise RuntimeError("requirements SHA-256 mismatch")
    pins = {}
    for line in requirements.read_text().splitlines():
        name, separator, version = line.partition("==")
        if not separator or not name or not version or name in pins:
            raise RuntimeError("invalid or duplicate package pin")
        pins[name] = version
        actual = importlib.metadata.version(name)
        if actual != version:
            raise RuntimeError(f"package pin mismatch: {name} {actual} != {version}")
    if any(pins.get(name) != version for name, version in expected["packages"].items()):
        raise RuntimeError("environment and requirements package pins differ")
    expected["environment_sha256"] = hashlib.sha256(environment_path.read_bytes()).hexdigest()
    return expected


def verify_extension(expected):
    directory = Path(
        os.environ.get("RV_STORAGE_EXTENSION_DIRECTORY", ROOT / "extensions")
    ).resolve()
    spec = expected["ducklake_extension"]
    binary = directory / Path(spec["path"]).relative_to("extensions")
    if not binary.is_file() or binary.is_symlink():
        raise RuntimeError("pinned DuckLake extension is missing or is a symlink")
    if binary.stat().st_size != spec["size_bytes"]:
        raise RuntimeError("DuckLake extension size mismatch")
    if hashlib.sha256(binary.read_bytes()).hexdigest() != spec["sha256"]:
        raise RuntimeError("DuckLake extension SHA-256 mismatch")
    return directory, binary.resolve()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def signature(ids):
    return {"eligible_count": len(ids), "ordered_ids_sha256": digest(ids)}


def fixture():
    assays = [
        {
            "assay_id": f"SYNTHETIC_A{i:04}",
            "participant_id": f"SYNTHETIC_P{i // 2:04}",
            "disease": "kabuki" if i % 3 == 0 else "comparison",
            "tissue": "blood" if i % 4 else "other",
        }
        for i in range(1000)
    ]
    qc = [{"assay_id": row["assay_id"], "qc_pass": i % 5 != 0} for i, row in enumerate(assays)]
    return assays, qc


def eligible(assays, qc):
    amap = {r["assay_id"]: r for r in assays}
    qmap = {r["assay_id"]: r for r in qc}
    if len(amap) != len(assays) or len(qmap) != len(qc):
        raise ValueError("duplicate assay key")
    if amap.keys() != qmap.keys():
        raise ValueError("incoherent assay/QC key sets")
    return sorted(
        k
        for k, a in amap.items()
        if a["disease"] == "kabuki" and a["tissue"] == "blood" and qmap[k]["qc_pass"]
    )


def replay_preflight(assays, qc, new_assay, new_qc):
    """One-writer application check, not a database uniqueness/concurrency guarantee."""
    eligible(assays, qc)
    a = [r for r in assays if r["assay_id"] == new_assay["assay_id"]]
    q = [r for r in qc if r["assay_id"] == new_qc["assay_id"]]
    if a or q:
        if a == [new_assay] and q == [new_qc]:
            return False
        raise ValueError("replayed key has different content")
    return True


NEW_A = {
    "assay_id": "SYNTHETIC_A1000",
    "participant_id": "SYNTHETIC_P0500",
    "disease": "kabuki",
    "tissue": "blood",
}
NEW_Q = {"assay_id": NEW_A["assay_id"], "qc_pass": True}


def read_manifest(path):
    m = json.loads(path.read_text())
    rows = {}
    for name, item in m["tables"].items():
        p = path.parent / item["path"]
        if hashlib.sha256(p.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("table hash mismatch")
        if m["format"] == "jsonl":
            rows[name] = [json.loads(line) for line in p.read_text().splitlines()]
        else:
            import pyarrow.parquet as pq

            rows[name] = pq.read_table(p).to_pylist()
    eligible(rows["assays"], rows["qc"])
    return m, rows


def file_snapshot(root, revision, assays, qc, fmt):
    eligible(assays, qc)
    directory = root / revision
    directory.mkdir()
    tables = {}
    for name, rows in (("assays", assays), ("qc", qc)):
        p = directory / f"{name}.{fmt}"
        if fmt == "jsonl":
            p.write_bytes(b"".join(encoded(row) + b"\n" for row in rows))
        else:
            import pyarrow as pa
            import pyarrow.parquet as pq

            pq.write_table(pa.Table.from_pylist(rows), p)
        tables[name] = {
            "path": str(p.relative_to(root)),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
    m = {"format": fmt, "revision": revision, "tables": tables}
    p = root / f"{revision}.json"
    p.write_bytes(encoded(m) + b"\n")
    return p


def file_query(manifest):
    m, rows = read_manifest(manifest)
    if m["format"] == "jsonl":
        return eligible(rows["assays"], rows["qc"])
    import duckdb

    with duckdb.connect() as con:
        return [
            r[0]
            for r in con.execute(
                "SELECT a.assay_id FROM read_parquet(?) a JOIN read_parquet(?) q USING(assay_id) "
                "WHERE a.disease='kabuki' AND a.tissue='blood' AND q.qc_pass ORDER BY a.assay_id",
                [str(manifest.parent / m["tables"][n]["path"]) for n in ("assays", "qc")],
            ).fetchall()
        ]


def fresh_check(engine, freeze, expected):
    cp = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--read", engine, "--freeze", str(freeze)],
        capture_output=True,
        text=True,
        check=True,
    )
    actual = json.loads(cp.stdout)
    assert actual == signature(expected), (actual, signature(expected))
    return actual


def run_files(root, fmt):
    assays, qc = fixture()
    original = eligible(assays, qc)
    f0 = file_snapshot(root, "r0", assays, qc, fmt)
    assert file_query(f0) == original
    # A partial pair is not published; the original manifest remains readable.
    try:
        eligible(assays + [NEW_A], qc)
    except ValueError:
        partial = "application rejected unpaired staged rows; frozen manifest unchanged"
    else:
        raise AssertionError("mixed tables accepted")
    assert file_query(f0) == original
    assert replay_preflight(assays, qc, NEW_A, NEW_Q)
    assays.append(NEW_A)
    qc.append(NEW_Q)
    f1 = file_snapshot(root, "r1", assays, qc, fmt)
    assert file_query(f1) == eligible(assays, qc)
    assert not replay_preflight(assays, qc, NEW_A, NEW_Q)
    target = original[0]
    qc = [dict(row, qc_pass=False) if row["assay_id"] == target else row for row in qc]
    f2 = file_snapshot(root, "r2", assays, qc, fmt)
    assert file_query(f2) == eligible(assays, qc)
    assert file_query(f0) == original
    if fmt == "parquet":
        # Explicit string type avoids representing an all-null field as Arrow null type.
        import pyarrow as pa
        import pyarrow.parquet as pq

        table = pq.read_table(root / "r2/assays.parquet")
        schema_path = root / "nullable-annotation.parquet"
        pq.write_table(
            table.append_column("annotation", pa.array([None] * len(assays), type=pa.string())),
            schema_path,
        )
        reread = pq.read_table(schema_path)
        assert reread.schema.field("annotation").type == pa.string()
        assert reread.column("annotation").null_count == len(assays)
        assert eligible(reread.to_pylist(), qc) == eligible(assays, qc)
    else:
        f3 = file_snapshot(root, "r3", [dict(row, annotation=None) for row in assays], qc, fmt)
        _, rows = read_manifest(f3)
        assert all(row["annotation"] is None for row in rows["assays"])
        assert file_query(f3) == eligible(assays, qc)
    return {
        "status": "pass",
        "initial": signature(original),
        "after_append": signature(file_query(f1)),
        "after_qc_correction": signature(file_query(f2)),
        "rows_after_replay": len(assays),
        "idempotence": "application same-key/same-content preflight; replay performs no write",
        "partial_update": partial,
        "nullable_annotation": "pass; existing identifiers/query preserved",
        "fresh_process_old_freeze": fresh_check(fmt, f0, original),
        "freeze": str(f0),
        "schema_evolution": "new immutable file version; no in-place update",
    }


def ice_rows(table, snapshot=None):
    return table.scan(snapshot_id=snapshot).to_arrow().to_pylist()


def read_ice_freeze(path):
    from pyiceberg.catalog import load_catalog

    m = json.loads(path.read_text())
    cat = load_catalog("qualification", type="sql", uri=m["catalog_uri"], warehouse=m["warehouse"])
    rows = {}
    for name, spec in m["tables"].items():
        table = cat.load_table("research." + name)
        assert str(table.metadata.table_uuid) == spec["uuid"]
        rows[name] = ice_rows(table, spec["snapshot_id"])
    return eligible(rows["assays"], rows["qc"])


def run_iceberg(root):
    import pyarrow as pa
    from pyiceberg.catalog import load_catalog
    from pyiceberg.types import StringType

    assays, qc = fixture()
    original = eligible(assays, qc)
    uri = "sqlite:///" + str(root / "catalog.sqlite")
    warehouse = (root / "warehouse").as_uri()
    cat = load_catalog("qualification", type="sql", uri=uri, warehouse=warehouse)
    cat.create_namespace("research")
    a = cat.create_table("research.assays", pa.Table.from_pylist(assays).schema)
    q = cat.create_table("research.qc", pa.Table.from_pylist(qc).schema)
    a.append(pa.Table.from_pylist(assays))
    q.append(pa.Table.from_pylist(qc))
    assert eligible(ice_rows(a), ice_rows(q)) == original
    frozen = {"catalog_uri": uri, "warehouse": warehouse, "tables": {}}
    for name, table in (("assays", a), ("qc", q)):
        snapshot = table.current_snapshot().snapshot_id
        frozen["tables"][name] = {
            "uuid": str(table.metadata.table_uuid),
            "snapshot_id": snapshot,
            "schema_id": table.metadata.current_schema_id,
            "metadata_location": table.metadata_location,
        }
        table.manage_snapshots().create_tag(snapshot, "study-freeze").commit()
    f0 = root / "freeze.json"
    f0.write_bytes(encoded(frozen) + b"\n")
    assert replay_preflight(ice_rows(a), ice_rows(q), NEW_A, NEW_Q)
    a.append(pa.Table.from_pylist([NEW_A]))
    # Basic per-table commits expose a mixed current state before QC catches up.
    try:
        eligible(ice_rows(a), ice_rows(q))
    except ValueError:
        partial = "mixed latest snapshots observed; application coherence check rejects; old freeze readable"
    else:
        raise AssertionError("mixed current state unexpectedly coherent")
    assert read_ice_freeze(f0) == original
    q.append(pa.Table.from_pylist([NEW_Q]))
    assays.append(NEW_A)
    qc.append(NEW_Q)
    assert eligible(ice_rows(a), ice_rows(q)) == eligible(assays, qc)
    appended = signature(eligible(ice_rows(a), ice_rows(q)))
    before_replay = (a.current_snapshot().snapshot_id, q.current_snapshot().snapshot_id)
    assert not replay_preflight(ice_rows(a), ice_rows(q), NEW_A, NEW_Q)
    assert (a.current_snapshot().snapshot_id, q.current_snapshot().snapshot_id) == before_replay
    target = original[0]
    correction = {"assay_id": target, "qc_pass": False}
    q.upsert(pa.Table.from_pylist([correction]), join_cols=["assay_id"])
    qc = [correction if r["assay_id"] == target else r for r in qc]
    assert eligible(ice_rows(a), ice_rows(q)) == eligible(assays, qc)
    assert read_ice_freeze(f0) == original
    a.update_schema().add_column("annotation", StringType(), required=False).commit()
    current = ice_rows(a)
    assert len(current) == 1001 and all(r["annotation"] is None for r in current)
    assert eligible(current, ice_rows(q)) == eligible(assays, qc)
    return {
        "status": "pass",
        "initial": signature(original),
        "after_append": appended,
        "after_qc_correction": signature(eligible(current, ice_rows(q))),
        "rows_after_replay": len(current),
        "idempotence": "application same-key/same-content preflight; not exactly-once or concurrent guarantee",
        "partial_update": partial,
        "nullable_annotation": "pass; native nullable string schema evolution",
        "fresh_process_old_freeze": fresh_check("iceberg", f0, original),
        "freeze": str(f0),
        "catalog_scope": "PyIceberg SQLite development catalogue, single writer",
        "retention": "study-freeze tags created; expiry/physical cleanup not exercised",
    }


def lake_connect(m):
    import duckdb

    expected = verify_environment()
    extension_directory, binary = verify_extension(expected)
    c = duckdb.connect()
    c.execute("SET extension_directory=?", [str(extension_directory)])
    c.execute("LOAD ducklake")
    loaded = c.execute(
        "SELECT loaded, extension_version, install_path FROM duckdb_extensions() "
        "WHERE extension_name='ducklake'"
    ).fetchall()
    if (
        len(loaded) != 1
        or loaded[0][0] is not True
        or loaded[0][1] != expected["ducklake_extension"]["version"]
        or Path(loaded[0][2]).resolve() != binary
    ):
        c.close()
        raise RuntimeError("loaded DuckLake extension identity mismatch")
    verify_extension(expected)
    # Paths are generated in this private scratch directory, not untrusted inputs.
    c.execute(
        "ATTACH 'ducklake:" + m["catalog_path"].replace("'", "''") + "' AS lake "
        "(DATA_PATH '" + m["data_path"].replace("'", "''") + "')"
    )
    return c


def lake_rows(c, name, version=None):
    suffix = f" AT (VERSION => {int(version)})" if version is not None else ""
    cur = c.execute("SELECT * FROM lake." + name + suffix)
    names = [x[0] for x in cur.description]
    return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]


def lake_query(c, version=None):
    suffix = f" AT (VERSION => {int(version)})" if version is not None else ""
    eligible(lake_rows(c, "assays", version), lake_rows(c, "qc", version))
    return [
        row[0]
        for row in c.execute(
            "SELECT a.assay_id FROM (SELECT * FROM lake.assays" + suffix + ") a "
            "JOIN (SELECT * FROM lake.qc" + suffix + ") q USING(assay_id) "
            "WHERE a.disease='kabuki' AND a.tissue='blood' AND q.qc_pass ORDER BY a.assay_id"
        ).fetchall()
    ]


def run_ducklake(root):
    import pyarrow as pa

    assays, qc = fixture()
    original = eligible(assays, qc)
    m = {
        "catalog_path": str(root / "catalog.ducklake"),
        "data_path": str(root / "data"),
        "extension_directory": str(verify_extension(verify_environment())[0]),
    }
    c = lake_connect(m)
    for name, rows in (("assay_input", assays), ("qc_input", qc)):
        c.register(name, pa.Table.from_pylist(rows))
    c.execute("BEGIN")
    c.execute("CREATE TABLE lake.assays AS SELECT * FROM assay_input")
    c.execute("CREATE TABLE lake.qc AS SELECT * FROM qc_input")
    c.execute("COMMIT")
    assert lake_query(c) == original
    m["snapshot_id"] = c.execute("SELECT max(snapshot_id) FROM lake.snapshots()").fetchall()[0][0]
    f0 = root / "freeze.json"
    f0.write_bytes(encoded(m) + b"\n")
    other = c.cursor()
    c.register("new_assay", pa.Table.from_pylist([NEW_A]))
    c.register("new_qc", pa.Table.from_pylist([NEW_Q]))
    c.execute("BEGIN")
    c.execute("INSERT INTO lake.assays SELECT * FROM new_assay")
    assert lake_query(other) == original
    c.execute("ROLLBACK")
    assert lake_query(c) == original
    assert replay_preflight(lake_rows(c, "assays"), lake_rows(c, "qc"), NEW_A, NEW_Q)
    c.execute("BEGIN")
    c.execute("INSERT INTO lake.assays SELECT * FROM new_assay")
    c.execute("INSERT INTO lake.qc SELECT * FROM new_qc")
    c.execute("COMMIT")
    assays.append(NEW_A)
    qc.append(NEW_Q)
    assert lake_query(c) == eligible(assays, qc)
    appended = signature(lake_query(c))
    assert not replay_preflight(lake_rows(c, "assays"), lake_rows(c, "qc"), NEW_A, NEW_Q)
    target = original[0]
    c.execute("UPDATE lake.qc SET qc_pass=false WHERE assay_id=?", [target])
    qc = [dict(r, qc_pass=False) if r["assay_id"] == target else r for r in qc]
    assert lake_query(c) == eligible(assays, qc)
    assert lake_query(c, m["snapshot_id"]) == original
    c.execute("ALTER TABLE lake.assays ADD COLUMN annotation VARCHAR")
    current = lake_rows(c, "assays")
    assert len(current) == 1001 and all(r["annotation"] is None for r in current)
    assert lake_query(c) == eligible(assays, qc)
    final = signature(lake_query(c))
    extension = c.execute(
        "SELECT extension_name, extension_version, installed_from "
        "FROM duckdb_extensions() WHERE extension_name='ducklake'"
    ).fetchall()
    other.close()
    c.close()
    return {
        "status": "pass",
        "initial": signature(original),
        "after_append": appended,
        "after_qc_correction": final,
        "rows_after_replay": len(current),
        "idempotence": "application same-key/same-content preflight; not database-enforced uniqueness",
        "partial_update": "uncommitted assay-only insert invisible to second connection; ROLLBACK restored pair",
        "nullable_annotation": "pass; native ADD COLUMN VARCHAR",
        "fresh_process_old_freeze": fresh_check("ducklake", f0, original),
        "freeze": str(f0),
        "extension": extension,
        "catalog_scope": "local DuckDB catalogue; one process/writer",
        "retention": "old snapshot queried; snapshot expiry/cleanup not exercised",
    }


def read_only(engine, freeze):
    if engine in ("jsonl", "parquet"):
        ids = file_query(freeze)
    elif engine == "iceberg":
        ids = read_ice_freeze(freeze)
    else:
        m = json.loads(freeze.read_text())
        c = lake_connect(m)
        ids = lake_query(c, m["snapshot_id"])
        c.close()
    print(json.dumps(signature(ids)))


def main():
    if not __debug__:
        raise RuntimeError("qualification requires enabled assertions; remove -O/PYTHONOPTIMIZE")
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path)
    p.add_argument("--read", choices=["jsonl", "parquet", "iceberg", "ducklake"])
    p.add_argument("--freeze", type=Path)
    args = p.parse_args()
    if bool(args.read) != bool(args.freeze):
        p.error("--read and --freeze must be supplied together")
    if args.read and args.output:
        p.error("--output cannot be combined with --read")
    environment = verify_environment()
    verify_extension(environment)
    if args.read:
        read_only(args.read, args.freeze)
        return
    if not args.output:
        p.error("--output is required")
    out = args.output.resolve()
    out.mkdir(exist_ok=False)
    receipt = {
        "scope": "synthetic functional qualification; one writer; not a performance benchmark or production migration",
        "fixture": {
            "assays": 1000,
            "qc_rows": 1000,
            "participants": 500,
            "note": "repeated assays intentionally present; no independent-participant inference or scientific admission",
            "sha256": digest(fixture()),
        },
        "python": sys.version,
        "platform": platform.platform(),
        "environment_sha256": environment["environment_sha256"],
        "requirements_sha256": environment["requirements_sha256"],
        "ducklake_extension": environment["ducklake_extension"],
        "versions": {
            x: importlib.metadata.version(x)
            for x in ("duckdb", "pyarrow", "pyiceberg", "sqlalchemy")
        },
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "results": {},
        "limitations": [
            "file baseline is a minimal analogue, not execution of current repository publishers/readers",
            "timings include setup and validation and are not comparable query benchmarks",
            "same-key replay rejection is application-owned for every candidate; one writer only",
            "no multi-process write contention, remote publication, credentials, paid services or clinical data",
            "no process-kill crash test, snapshot garbage collection, compaction, matrix transport or numerical inference",
            "all original frozen data and catalogue state must remain available for recovery",
        ],
    }
    funcs = {
        "jsonl_manifest": lambda path: run_files(path, "jsonl"),
        "duckdb_parquet_manifest": lambda path: run_files(path, "parquet"),
        "pyiceberg_sqlite": run_iceberg,
        "ducklake_local": run_ducklake,
    }
    for name, function in funcs.items():
        path = out / name
        path.mkdir()
        started = time.perf_counter()
        try:
            result = function(path)
        except Exception as exc:
            result = {
                "status": "failed",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "traceback": traceback.format_exc(),
            }
        result["functional_run_wall_seconds"] = round(time.perf_counter() - started, 6)
        files = [p for p in path.rglob("*") if p.is_file()]
        result["retained_file_count"] = len(files)
        result["retained_bytes"] = sum(p.stat().st_size for p in files)
        receipt["results"][name] = result
        (out / "receipt.json").write_bytes(json.dumps(receipt, indent=2).encode() + b"\n")
        print(name + ": " + result["status"], flush=True)
    print(str(out / "receipt.json"))
    if any(r["status"] != "pass" for r in receipt["results"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
