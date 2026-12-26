"""Generate and recheck only the reviewed GSE299394 tables and factual object index."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import duckdb
import matrix
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from inspect_tables import fetch, hosted, ms, sha, source_url, verify_metadata
from matrix import require

ACCESSION = "GSE299394"
OBJECT = "GSE299394_Sample_bVals_detP.txt.gz"
DIGEST = ms.PUBLIC_SOURCE
INDEX = "source_index.parquet"
QUERY = """
SELECT s.sample_id, count(*) AS n, count(f.beta_value), count(f.detection_p_value),
       bit_xor(hash(f.probe_id, f.beta_value, f.detection_p_value, m.mapping_status))
FROM features f
JOIN sample_metadata s USING (dataset_id,source_sha256,sample_id)
JOIN feature_entity_map m USING (dataset_id,source_sha256,probe_id)
GROUP BY s.sample_id ORDER BY s.sample_id LIMIT 18
""".strip()


def public_source(plan):
    rows = [r for r in plan["objects"] if r["sha256"] == DIGEST]
    require(len(rows) == 1, "selection")
    source = rows[0]
    require(
        source["accession"] == ACCESSION
        and source["size_bytes"] == 124175852
        and source["filename"] == OBJECT
        and source["format"] == "array_matrix"
        and source["path_in_repo"] == f"bronze/geo/{ACCESSION}/{OBJECT}"
        and source["profile"]["channels"] == ["beta_value", "detection_p_value"]
        and source["profile"]["layout"] == "blocked"
        and not source["profile"].get("auxiliary_columns"),
        "source_scope",
    )
    return source


def source_index(plan):
    """One row per reviewed object. No person, gene, probe or sample information."""
    rows = []
    for o in sorted(plan["objects"], key=lambda r: r["path_in_repo"]):
        archive = o["archive_evidence"] or {}
        details = plan["series"][o["accession"]]
        profile = o["profile"]
        rows.append(
            {
                "accession": o["accession"],
                "scope": o["scope"],
                "format": o["format"],
                "hub_repository": plan["hub_repository"],
                "hub_revision": plan["hub_revision"],
                "release_id": o["release_id"],
                "manifest_sha256": o["manifest_sha256"],
                "object_path": o["path_in_repo"],
                "source_url": o["source_url"],
                "source_sha256": o["sha256"],
                "size_bytes": o["size_bytes"],
                "notice_path": f"releases/{o['release_id']}/NOTICE.md",
                "notice_sha256": o["notice_sha256"],
                "idat_members": archive.get("idat_members"),
                "inspection_tier": archive.get("tier"),
                "inspection_sha256": archive.get("receipt_sha256"),
                "series_assay_memberships": details["assay_memberships"],
                "series_platforms": details["platforms"],
                "measurement_columns": profile["columns"]
                - int(profile["corner"])
                - profile.get("auxiliary_columns", 0)
                if profile
                else None,
                "numerical_scope": o["numerical_scope"],
                "source_channels": ms.channels_of(profile) if profile else None,
                "channel_units": [o["channel_units"][c] for c in ms.channels_of(profile)]
                if profile
                else None,
                "numerical_release": o["sha256"] == DIGEST,
                "scientific_admission": False,
            }
        )
    require(
        len(rows) == 50 and sum(r["numerical_release"] for r in rows) == 1,
        "index_scope",
    )
    return pa.Table.from_pylist(rows)


def check_metadata(path):
    """Only the standard Arrow schema marker may accompany the typed columns."""

    def clean(field):
        return not field.metadata and all(
            clean(field.type.field(i)) for i in range(field.type.num_fields)
        )

    with pq.ParquetFile(path) as dataset:
        schema = dataset.schema_arrow
        require(
            set(dataset.metadata.metadata or {}) == {b"ARROW:schema"}
            and not schema.metadata
            and all(clean(f) for f in schema),
            "public_metadata",
        )


def disclosure_check(out, item, stats):
    """Only the non-participant technical projection is eligible to leave the runner."""
    size = stats["probes"]
    require(
        size > 0
        and stats["features"] == stats["joined_rows"] == 17 * size
        and stats["samples"] == 17
        and stats["unpaired_columns"] == 0
        and stats["measurement_cells"] == 34 * size
        and stats["scientific_admission"] is False,
        "public_dimensions",
    )
    for name in matrix.TABLES:
        check_metadata(out / name)
    sample_table = pq.read_table(out / matrix.TABLES[1])
    expected = matrix.samples(item, ["GPL21145"], [[i, i + 17] for i in range(17)])
    require(sample_table.equals(expected), "public_sample_fields")
    mapping = pq.read_table(out / matrix.TABLES[2])
    ids = mapping["probe_id"]
    require(
        len(ids) == size and not ids.null_count and matrix.probe_classes(ids)["other"] == 0,
        "public_probe_vocabulary",
    )
    expected = matrix.feature_map(item, [pa.table({"probe": ids})])
    require(mapping.equals(expected), "public_mapping")
    schema = {
        "dataset_id": pa.string(),
        "source_sha256": pa.string(),
        "sample_id": pa.string(),
        "probe_id": pa.string(),
        "beta_value": pa.float64(),
        "gene_symbol": pa.string(),
        "detection_p_value": pa.float64(),
    }
    with pq.ParquetFile(out / matrix.TABLES[0]) as dataset:
        require(
            dataset.metadata.num_rows == size * 17 and dataset.schema_arrow == pa.schema(schema),
            "public_feature_fields",
        )
        for batch in dataset.iter_batches(columns=["gene_symbol", "probe_id", "sample_id"]):
            gene, probe, sample = batch.columns
            require(
                gene.null_count == len(gene)
                and not sample.null_count
                and not probe.null_count
                and pc.all(pc.is_in(sample, value_set=sample_table["sample_id"])).as_py(),
                "public_feature_scope",
            )


def query(paths, *, remote=False, temporary=None):
    config = {"threads": 2, "memory_limit": "2GB"}
    if temporary is not None:
        config["temp_directory"] = str(Path(temporary) / "spill")
    with duckdb.connect(config=config) as db:
        if remote:
            db.execute("INSTALL httpfs")
            db.execute("LOAD httpfs")
            db.execute("SET http_timeout=90")
        for label, path in zip(matrix.TABLES, paths, strict=True):
            db.read_parquet(str(path)).create_view(Path(label).stem)
        rows = db.execute(QUERY).fetchall()
    require(
        len(rows) == 17 and len({r[1] for r in rows}) == 1 and rows[0][1] > 0,
        "query_cardinality",
    )
    return {
        "row_limit": 18,
        "technical_keys": len(rows),
        "joined_rows": sum(r[1] for r in rows),
        "result_sha256": hashlib.sha256(
            json.dumps(rows, separators=(",", ":")).encode()
        ).hexdigest(),
    }


def generate(out: Path):
    hosted()
    plan = ms.plan()
    source = public_source(plan)
    verify_metadata([source], plan["hub_revision"])
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        payload = Path(temporary) / "matrix.gz"
        fetch(source, plan["hub_revision"], payload)
        stats = matrix.convert(payload, out, source, plan["series"][ACCESSION]["platforms"])
    return check(out, plan, source, stats)


def check(out, plan, source, stats):
    require(public_source(plan) == source, "source_scope")
    disclosure_check(out, source, stats)
    data = source_index(plan)
    pq.write_table(data, out / INDEX, compression="zstd")
    check_metadata(out / INDEX)
    require(pq.read_table(out / INDEX).equals(data), "index_roundtrip")
    check = query([out / f for f in matrix.TABLES], temporary=out.parent)
    require(check["joined_rows"] == stats["joined_rows"], "public_join")
    files = {
        f: {"size_bytes": (out / f).stat().st_size, "sha256": sha(out / f)}
        for f in (*matrix.TABLES, INDEX)
    }
    return {"stats": stats, "query": check, "files": files}


def receive_public(payloads, revision, work):
    """Verify every immutable byte, then issue a bounded grouped query over public URLs."""
    hosted()
    require(
        len(payloads) == 8 and sum(p.size_bytes for p in payloads) <= 512 * 1024**2,
        "readback_bound",
    )
    urls = {}
    with tempfile.TemporaryDirectory(dir=work.parent) as temporary:
        for payload in payloads:
            name = Path(payload.path_in_repo).name
            file = Path(temporary) / name
            record = {
                "path_in_repo": payload.path_in_repo,
                "size_bytes": payload.size_bytes,
                "sha256": payload.sha256,
            }
            fetch(record, revision, file)
            if name in (*matrix.TABLES, INDEX):
                urls[name] = source_url(record, revision)
        require(set(urls) == set(matrix.TABLES) | {INDEX}, "remote_table_set")
        require(
            source_index(ms.plan()).equals(pq.read_table(Path(temporary) / INDEX)),
            "remote_index",
        )
        return query([urls[t] for t in matrix.TABLES], remote=True, temporary=temporary)
