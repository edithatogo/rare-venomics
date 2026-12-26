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
from inspect_tables import category, ms

TABLES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")
SEPARATORS = {"tab": "\t", "comma": ","}
MAX_LINE = 1024 * 1024
BLOCK = 4 * 1024 * 1024
MAX_EXPANDED = ms.MAX_EXPANDED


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


def separate_columns(labels, indices, profile):
    """A role is independent of whether a file also supplies a unique technical key."""
    allowed = profile["header_classes"]
    exception = profile.get("neutral_exception", {})
    entries = {}
    neutral = 0
    width = len(profile["channels"])
    require(len(allowed) == width, "channel_count")
    for positions in indices:
        for channel, i in enumerate(positions):
            seen = category(labels[i])
            if seen in allowed[channel].split("|"):
                entries[i] = channel
            elif seen == "other" and channel == exception.get("channel"):
                neutral += 1
                entries[i] = width
            else:
                raise ProjectionError("channel_order")
    require(neutral == exception.get("count", 0), "ambiguous_count")
    return [
        [i if k == entries[i] else None for k in range(len(ms.channels_of(profile)))]
        for i in range(len(labels))
    ]


def groups(labels, profile):
    """Only unique and identical channel-stripped labels may share a technical key."""
    channels = profile["channels"]
    layout = profile["layout"]
    width = len(channels)
    require(0 < width == len(set(channels)) and set(channels) <= set(ms.UNITS), "unknown_channels")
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
        if "header_classes" in profile:
            separate_columns(labels, indices, profile)
        return indices
    split = separate_columns(labels, indices, profile)
    if "neutral_exception" in profile:
        return split
    keys = set()
    for group in indices:
        names = [
            channel_key(labels[i].strip(), role) for i, role in zip(group, channels, strict=True)
        ]
        if not (len(set(names)) == 1 and names[0] and names[0] not in keys):
            require(profile.get("allow_unpaired"), "ambiguous_header")
            return split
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
            "source_sha256": pa.repeat(item["sha256"], count),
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


def probe_classes(ids):
    counts = {}
    for tag, pattern in (
        ("cg", r"^cg[0-9]{8}(?:_[A-Z]{2}[0-9]{2})?$"),
        ("ch", r"^ch[.][0-9XY]+[.][0-9]+[FR](?:_[A-Z]{2}[0-9]{2})?$"),
        ("rs", r"^rs[0-9]{1,12}$"),
    ):
        counts[tag] = pc.sum(pc.match_substring_regex(ids, pattern)).as_py()
    counts["other"] = len(ids) - sum(counts.values())
    return counts


def feature_map(item, axes):
    axis = pa.concat_tables(axes).combine_chunks()
    probe_ids = axis["probe"]
    n = len(probe_ids)
    require(n and pc.count_distinct(probe_ids).as_py() == n, "duplicate_probe")
    return pa.table(
        {
            "dataset_id": pa.repeat(item["accession"], n),
            "source_sha256": pa.repeat(item["sha256"], n),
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
        null_values=ms.NULLS,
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
    require(
        not pc.any(
            pc.is_in(
                pc.utf8_upper(probes),
                value_set=pa.array(["NULL", "NAN", "NA", ".", "NONE", "-", "INF"]),
            )
        ).as_py(),
        "probe_key",
    )
    obs = table.num_rows * len(columns)
    result = {
        "dataset_id": pa.repeat(item["accession"], obs),
        "source_sha256": pa.repeat(item["sha256"], obs),
        "sample_id": pa.concat_arrays([pa.repeat(k, table.num_rows) for k in sample_ids]),
        "probe_id": pa.concat_arrays([probes] * len(columns)),
        "beta_value": pa.nulls(obs, pa.float64()),
        "gene_symbol": pa.nulls(obs, pa.string()),
    }
    for j, name in enumerate(ms.channels_of(item["profile"])):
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


def blocks(source, item, platforms, block_size, stats, *, raw=False):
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
            yield table if raw else features(table, item, sample_ids, columns)
        require(
            total == profile.get("expanded_bytes", total)
            and digest.hexdigest() == profile.get("expanded_sha256", digest.hexdigest()),
            "expanded_identity",
        )
        stats.update(expanded_bytes=total, expanded_sha256=digest.hexdigest())


JOIN_ROWS = ms.MAX_JOIN_ROWS


def sql_check(db, values, mapping, stats):
    """Join bounded slices of the actual Parquet row group with its two axes."""
    db.register("feature_entity_map", mapping.select(["dataset_id", "source_sha256", "probe_id"]))
    keys = values.select(["dataset_id", "source_sha256", "sample_id", "probe_id"])
    for offset in range(0, len(keys), JOIN_ROWS):
        batch = keys.slice(offset, JOIN_ROWS)
        db.register("features", batch)
        count = db.execute("""
            SELECT count(*) FROM features
            JOIN sample_metadata USING (dataset_id, source_sha256, sample_id)
            JOIN feature_entity_map USING (dataset_id, source_sha256, probe_id)
        """).fetchall()[0][0]
        require(count == len(batch), "join_cardinality")
        stats["joined_rows"] += count
        stats["join_batches"] += 1
        stats["largest_join"] = max(stats["largest_join"], count)
        db.unregister("features")
    db.unregister("feature_entity_map")


def compare_block(values, metadata, raw, item):
    """Independently address source columns from the stored technical keys."""
    width = len(raw)
    channels = ms.channels_of(item["profile"])
    expected_names = list(
        dict.fromkeys(
            [
                "dataset_id",
                "source_sha256",
                "sample_id",
                "probe_id",
                "beta_value",
                "gene_symbol",
                *channels,
            ]
        )
    )
    require(
        len(values) == width * len(metadata) and values.column_names == expected_names,
        "field_shape",
    )
    require(values["gene_symbol"].null_count == len(values), "annotation_leak")
    if "beta_value" not in channels:
        require(values["beta_value"].null_count == len(values), "unexpected_beta")
    for key, literal in (("dataset_id", item["accession"]), ("source_sha256", item["sha256"])):
        column = values[key]
        require(
            not column.null_count and pc.all(pc.equal(column, literal)).as_py(), "dataset_roundtrip"
        )
    n_aux = item["profile"].get("auxiliary_columns", 0)
    seen = []
    for j, (key, positions) in enumerate(
        zip(metadata["sample_id"].to_pylist(), metadata["source_columns"].to_pylist(), strict=True)
    ):
        part = values.slice(j * width, width)
        ids = part["sample_id"]
        require(
            not ids.null_count
            and pc.all(pc.equal(ids, key)).as_py()
            and part["probe_id"].equals(raw["probe"]),
            "axes_roundtrip",
        )
        for name, col in zip(channels, positions, strict=True):
            if col is None:
                require(part[name].null_count == width, "unexpected_channel")
            else:
                seen.append(col)
                require(part[name].equals(raw.column(col - 1)), "cell_roundtrip")
    require(
        sorted(seen) == list(range(2 + n_aux, len(raw.column_names) + 1)), "source_column_coverage"
    )


def verify(source, out, item, platforms, block_size, stats):
    """Reparse each source block and compare every field, key, null and float."""
    details = {}
    stats.update(joined_rows=0, join_batches=0, largest_join=0)
    with (
        closing(blocks(source, item, platforms, block_size, details, raw=True)) as incoming,
        pq.ParquetFile(out / TABLES[0]) as stored,
        duckdb.connect(
            config={"threads": 2, "memory_limit": "2GB", "temp_directory": str(out / "spill")}
        ) as db,
    ):
        metadata = pq.read_table(out / TABLES[1])
        require(next(incoming).equals(metadata), "sample_roundtrip")
        mapping = pq.read_table(out / TABLES[2])
        db.register(
            "sample_metadata", metadata.select(["dataset_id", "source_sha256", "sample_id"])
        )
        probes = []
        offset = 0
        for i, raw in enumerate(incoming):
            values = stored.read_row_group(i)
            compare_block(values, metadata, raw, item)
            sql_check(db, values, mapping.slice(offset, len(raw)), stats)
            del values
            offset += len(raw)
            probes.append(raw.select([n for n in raw.column_names if not n.startswith("v")]))
        require(stored.num_row_groups == len(probes), "unexpected_row_groups")
        require(
            feature_map(item, probes).equals(mapping) and offset == len(mapping), "map_roundtrip"
        )
        require(all(stats[k] == v for k, v in details.items()), "changed_source")
        require(
            stats["joined_rows"] == len(metadata) * len(mapping) == stats["features"],
            "join_cardinality",
        )
        stats.update(
            probes=len(mapping),
            samples=len(metadata),
            probe_classes=probe_classes(mapping["probe_id"]),
        )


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
    channels = ms.channels_of(item["profile"])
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
            mapping = feature_map(item, probes)
            probes.clear()
            pq.write_table(mapping, out / TABLES[2], compression="zstd")
        del mapping, metadata, table, axis
        verify(source, out, item, platforms, block_size, stats)
        return stats
    except Exception:
        shutil.rmtree(out)
        raise
