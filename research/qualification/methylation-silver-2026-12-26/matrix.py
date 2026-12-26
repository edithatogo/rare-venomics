"""Lossless, file-local numerical projections. No sample-label export or gene inference."""

from __future__ import annotations

import csv
import gzip
import hashlib
import re
import shutil
from contextlib import closing
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as arrow_csv
import pyarrow.parquet as pq

TABLES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")
UNITS = {
    "beta_value": "fraction",
    "detection_p_value": "probability",
    "m_value": "source_M",
    "signal_a": "source_intensity",
    "signal_b": "source_intensity",
    "signal_methylated": "source_intensity",
    "signal_unmethylated": "source_intensity",
    "signal": "source_intensity",
    "beta_prime": "source_beta_prime",
    "reported_value": "source_unspecified",
}
SEPARATORS = {"tab": "\t", "comma": ","}
NULLS = ["", "NA", "NaN", "NAN", "nan", "N/A", "NULL", "null", "#N/A", "."]
MAX_LINE = 1024 * 1024
BLOCK = 4 * 1024 * 1024
MAX_EXPANDED = 32 * 1024**3


class ProjectionError(ValueError):
    """Fixed validation codes only. No cell contents or external exception text."""


def require(test, code):
    if not test:
        raise ProjectionError(code)


SUFFIXES = {
    "beta_value": r"(?:avg[._ -]?)?b(?:eta(?:[._ -]?values?)?|vals?)",
    "detection_p_value": r"(?:(?:detection|detect|det)[._ -]?)?p(?:[._ -]?val(?:ue)?)?",
    "signal_unmethylated": r"(?:unmeth(?:ylated)?(?:[._ -]?signals?)?|u)",
    "signal_methylated": r"(?:meth(?:ylated)?(?:[._ -]?signals?)?|m)",
    "signal_a": r"(?:signal[._ -]?)?a",
    "signal_b": r"(?:signal[._ -]?)?b",
}


def channel_key(label, channel):
    """Strip a single known channel marker at an edge, preserving the source key."""
    marker = SUFFIXES.get(channel)
    if marker is None:
        return label
    pattern = rf"(?i)^(?:{marker})(?:[._ -]+|$)|(?:[._ -]+|^)(?:{marker})$"
    return re.sub(pattern, "", label, count=1)


def groups(labels, profile):
    """Only unique and identical channel-stripped labels may share a technical key."""
    channels = profile["channels"]
    layout = profile["layout"]
    width = len(channels)
    require(0 < width == len(set(channels)) and set(channels) <= set(UNITS), "unknown_channels")
    require(len(labels) == profile["columns"], "header_width")
    offset = profile.get("auxiliary_columns", 0)
    labels = labels[int(profile["corner"]) + offset :]
    count, rem = divmod(len(labels), width)
    require(0 < count <= 10000 and rem == 0, "incomplete_groups")
    require(all(x.strip() for x in labels), "blank_header")
    require(
        profile.get("allow_repeated_headers") or len(set(labels)) == len(labels), "repeated_header"
    )
    if layout in {"single", "interleaved"}:
        require((width == 1) == (layout == "single"), "group_width")
        indices = [list(range(i, i + width)) for i in range(0, len(labels), width)]
    elif layout == "blocked":
        indices = [[a + count * j for j in range(width)] for a in range(count)]
    else:
        raise ProjectionError("unknown_layout")
    if width == 1:
        return indices
    keys = set()
    for group in indices:
        names = [
            channel_key(labels[i].strip(), role) for i, role in zip(group, channels, strict=True)
        ]
        if not (len(set(names)) == 1 and names[0] and names[0] not in keys):
            require(profile.get("allow_unpaired"), "ambiguous_header")
            # Keep columns distinct. Their order and length never prove an identity.
            return sorted(
                (
                    [i if k == j else None for k in range(width)]
                    for group in indices
                    for j, i in enumerate(group)
                ),
                key=lambda g: next(i for i in g if i is not None),
            )
        keys.add(names[0])
    return indices


def samples(item, platforms, groups):
    count = len(groups)
    local = item["sha256"][:16]
    first = 2 + item["profile"].get("auxiliary_columns", 0)
    positions = [[None if i is None else i + first for i in g] for g in groups]
    ids = [f"{local}-c{next(i for i in g if i is not None)}" for g in positions]
    status = [
        "unpaired_column"
        if None in g
        else ("verified_header_key" if len(g) > 1 else "source_column_only")
        for g in groups
    ]
    return pa.table(
        {
            "dataset_id": pa.repeat(item["accession"], count),
            "sample_id": pa.array(ids),
            "tissue": pa.nulls(count, pa.string()),
            "condition": pa.nulls(count, pa.string()),
            "batch": pa.nulls(count, pa.string()),
            "platform": pa.repeat(platforms[0], count)
            if len(platforms) == 1
            else pa.nulls(count, pa.string()),
            "source_columns": pa.array(positions, pa.list_(pa.int32())),
            "linkage": pa.array(status),
        }
    )


def feature_map(accession, axes):
    axis = pa.concat_tables(axes).combine_chunks()
    probe_ids = axis["probe"]
    n = len(probe_ids)
    require(n and pc.count_distinct(probe_ids).as_py() == n, "duplicate_probe")
    return pa.table(
        {
            "dataset_id": pa.repeat(accession, n),
            "probe_id": probe_ids,
            "genome_build": pa.nulls(n, pa.string()),
            "mapping_status": pa.repeat("unmapped", n),
            "entity_id": pa.nulls(n, pa.string()),
            "gene_symbol": pa.nulls(n, pa.string()),
            **{name: axis[name] for name in axis.column_names[1:]},
        }
    )


def read_block(stream, block_size):
    payload = stream.read(block_size)
    if payload and not payload.endswith(b"\n"):
        tail = stream.readline(MAX_LINE + 1)
        require(len(tail) <= MAX_LINE, "row_too_long")
        payload += tail
    return payload


def parse(data, names, delimiter):
    options = arrow_csv.ConvertOptions(
        column_types={
            name: pa.float64() if name.startswith("v") else pa.string() for name in names
        },
        null_values=NULLS,
        strings_can_be_null=False,
    )
    return arrow_csv.read_csv(
        pa.BufferReader(data),
        read_options=arrow_csv.ReadOptions(
            column_names=names, block_size=len(data) + 1, use_threads=False
        ),
        convert_options=options,
        parse_options=arrow_csv.ParseOptions(delimiter=delimiter, ignore_empty_lines=False),
    ).combine_chunks()


def features(table, item, sample_ids, columns):
    """Traverse samples in source order within a bounded row block."""
    probes = table.column(0).chunk(0)
    require(
        pc.all(pc.match_substring_regex(probes, r"^[A-Za-z0-9_:.+-]{1,180}$")).as_py(), "probe_key"
    )
    obs = table.num_rows * len(columns)
    result = {
        "dataset_id": pa.repeat(item["accession"], obs),
        "sample_id": pa.concat_arrays([pa.repeat(k, table.num_rows) for k in sample_ids]),
        "probe_id": pa.concat_arrays([probes] * len(columns)),
        "beta_value": pa.nulls(obs, pa.float64()),
        "gene_symbol": pa.nulls(obs, pa.string()),
    }
    for j, name in enumerate(item["profile"]["channels"]):
        array = pa.concat_arrays(
            [
                pa.nulls(table.num_rows, pa.float64())
                if group[j] is None
                else table["v" + str(group[j])].chunk(0)
                for group in columns
            ]
        )
        if array.null_count < len(array):
            require(pc.all(pc.is_finite(array)).as_py(), "nonfinite_value")
            if name in ("beta_value", "detection_p_value"):
                lo, hi = pc.min_max(array).as_py().values()
                require(
                    0 <= lo and hi <= 1,
                    "beta_domain" if name == "beta_value" else "detection_domain",
                )
        result[name] = array
    return table.select([n for n in table.column_names if not n.startswith("v")]), pa.table(result)


def blocks(source, item, platforms, block_size, stats):
    profile = item["profile"]
    delimiter = SEPARATORS[profile["delimiter"]]
    with gzip.open(source, "rb") as stream:
        header = stream.readline(MAX_LINE + 1)
        require(0 < len(header) <= MAX_LINE, "header_size")
        labels = next(csv.reader([header.decode("utf-8-sig")], delimiter=delimiter, strict=True))
        columns = groups(labels, profile)
        attributes = profile.get("auxiliary_columns", 0)
        width = len(labels) - int(profile["corner"]) - attributes
        stats.update(unpaired_columns=sum(None in g for g in columns), measurement_columns=width)
        names = (
            ["probe"]
            + [f"source_axis_{j + 2}" for j in range(attributes)]
            + [f"v{i}" for i in range(width)]
        )
        sample_table = samples(item, platforms, columns)
        sample_ids = sample_table["sample_id"].to_pylist()
        yield sample_table
        total = len(header)
        digest = hashlib.sha256(header)
        limit = min(MAX_EXPANDED, profile.get("expanded_bytes", MAX_EXPANDED))
        while data := read_block(stream, block_size):
            total += len(data)
            require(total <= limit, "expanded_bound")
            digest.update(data)
            try:
                table = parse(data, names, delimiter)
            except pa.ArrowInvalid as exc:
                error = str(exc)
                number = next(
                    (
                        i
                        for i, x in enumerate(
                            (
                                "#DIV/0!",
                                "#VALUE!",
                                "#N/A!",
                                "NaN",
                                "NA",
                                "n/a",
                                "null",
                                "NULL",
                                "-",
                                " ",
                                "#NUM!",
                                ".",
                            )
                        )
                        if f"'{x}'" in error
                    ),
                    None,
                )
                if "Expected" in error:
                    raise ProjectionError("row_width") from None
                if number is not None:
                    raise ProjectionError("missing_marker_" + str(number)) from None
                raise ProjectionError("parse") from None
            yield features(table, item, sample_ids, columns)
        require(
            total == profile.get("expanded_bytes", total)
            and digest.hexdigest() == profile.get("expanded_sha256", digest.hexdigest()),
            "expanded_identity",
        )
        stats.update(expanded_bytes=total, expanded_sha256=digest.hexdigest())


def sql_check(db, paths):
    for name, path in zip(TABLES, paths, strict=True):
        db.read_parquet(str(path)).create_view(name.removesuffix(".parquet"))
    return db.execute("""
        SELECT count(*) FROM features
        JOIN sample_metadata USING (dataset_id, sample_id)
        JOIN feature_entity_map USING (dataset_id, probe_id)
    """).fetchone()[0]


def verify(source, out, item, platforms, block_size, stats):
    """Reparse each source block and compare every field, key, null and float."""
    details = {}
    with (
        closing(blocks(source, item, platforms, block_size, details)) as incoming,
        pq.ParquetFile(out / TABLES[0]) as stored,
    ):
        metadata = next(incoming)
        require(metadata.equals(pq.read_table(out / TABLES[1])), "sample_roundtrip")
        probes = []
        for i, (axis, expected) in enumerate(incoming):
            require(stored.read_row_group(i).equals(expected), "matrix_roundtrip")
            probes.append(axis)
        require(stored.num_row_groups == len(probes), "unexpected_row_groups")
        mapping = feature_map(item["accession"], probes)
        require(mapping.equals(pq.read_table(out / TABLES[2])), "map_roundtrip")
        require(all(stats[k] == v for k, v in details.items()), "changed_source")
    with duckdb.connect(config={"threads": 2, "memory_limit": "2GB"}) as db:
        joined = sql_check(db, [out / file for file in TABLES])
        require(joined == len(metadata) * len(mapping) == stats["features"], "join_cardinality")
        stats.update(joined_rows=joined, probes=len(mapping), samples=len(metadata))


def convert(source: Path, out: Path, item: dict, platforms: list[str], *, block_size: int = BLOCK):
    require(not out.exists() and not out.is_symlink(), "occupied_output")
    require(
        not source.is_symlink()
        and source.is_file()
        and source.stat().st_size == item["size_bytes"],
        "compressed_size",
    )
    with source.open("rb") as f:
        require(
            hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"], "compressed_identity"
        )
    channels = item["profile"]["channels"]
    stats = {"features": 0, "nulls": {k: 0 for k in channels}, "scientific_admission": False}
    out.mkdir(mode=0o700)
    try:
        with closing(blocks(source, item, platforms, block_size, stats)) as incoming:
            metadata = next(incoming)
            positions = metadata["source_columns"].to_pylist()
            stats["measurement_cells"] = 0
            missing_channels = {
                name: sum(row[j] is None for row in positions) for j, name in enumerate(channels)
            }
            pq.write_table(metadata, out / TABLES[1], compression="zstd")
            probes = []
            writer = None
            try:
                for axis, table in incoming:
                    probes.append(axis)
                    if writer is None:
                        writer = pq.ParquetWriter(out / TABLES[0], table.schema, compression="zstd")
                    writer.write_table(table, row_group_size=len(table))
                    stats["features"] += len(table)
                    stats["measurement_cells"] += len(axis) * stats["measurement_columns"]
                    for name in channels:
                        absent = missing_channels[name] * len(axis)
                        stats["nulls"][name] += table[name].null_count - absent
            finally:
                if writer is not None:
                    writer.close()
            require(len(probes) > 0, "empty_matrix")
            mapping = feature_map(item["accession"], probes)
            pq.write_table(mapping, out / TABLES[2], compression="zstd")
        verify(source, out, item, platforms, block_size, stats)
        return stats
    except Exception:
        shutil.rmtree(out)
        raise
