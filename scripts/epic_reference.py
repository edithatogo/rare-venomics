#!/usr/bin/env python3
"""Bounded EPIC/EPICv2 reference census; retain aggregates, never raw annotations.

Positional companions are joined only after checking their exact immutable pins.
Every full identifier contributes to the lineage hash. Recognized CpG suffixes
form groups without choosing a representative or inferring a genomic position.
Opaque YAME masks are source/index qualified, never decoded or applied here.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import platform
import re
import resource
import tempfile
import time
import urllib.request
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import zip_longest
from pathlib import Path
from typing import cast

from acquisition_batch import NoRedirect
from qualify_limma import digest, git, read_object, require
from qualify_preprocessing import Q_TRACKS, checked_file, object_field

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "research/contracts/epic-platform-reference-v1.json"
REVISION = "678acbeddfb746c1ddfa24c5c1ca9f5197a61ee2"
REPOSITORY = "https://github.com/zhou-lab/InfiniumAnnotation"
BASE_URL = f"https://raw.githubusercontent.com/zhou-lab/InfiniumAnnotation/{REVISION}/"
ASSETS = {
    "ordering": "ordering.tsv.gz",
    "coordinates": "hg38.coord.tsv.gz",
    "mask": "hg38.mask.cm",
    "mask_index": "hg38.mask.cm.idx",
    "extension": "typeI_ext.tsv.gz",
}
PLATFORMS = {"EPIC": ("B5", 866553), "EPICv2": ("A2", 937690)}
MAX_OBJECT_BYTES = 9_000_000
MAX_TSV_BYTES = 128 * 1024 * 1024
MAX_LINE_BYTES = 512
MAX_INDEX_BYTES = 8192
MAX_ROWS = 1_000_000
TIMEOUT_SECONDS = 120
CHUNK = 1024 * 1024
AUTOSOMES = {f"chr{i}" for i in range(1, 23)}
CPG = re.compile(r"cg[0-9]{8}")
EPICV2_CPG = re.compile(r"(cg[0-9]{8})_[TB][CO][12][1-9][0-9]*")
Anchor = tuple[str, int, str]


def load_contract(path: Path) -> dict[str, object]:
    require(path.is_file() and path.stat().st_size <= 128 * 1024, "contract size exceeds bound")
    require(not any(p.is_symlink() for p in [path, *path.parents]), "symlinked contract")
    contract = read_object(path)
    require(
        type(contract.get("schema_version")) is int
        and contract["schema_version"] == 1
        and contract.get("contract_id") == "epic-platform-reference-v1"
        and contract.get("source_repository") == REPOSITORY
        and contract.get("source_revision") == REVISION
        and contract.get("source_tree") == "9824016454a318835fca39ca612bace645e2f655"
        and contract.get("source_readme_blob") == "b859a7ff3266fc490ad71a3a0d14db3639c9ba1b"
        and contract.get("genome_build") == "hg38"
        and contract.get("scientific_admitted") is False
        and contract.get("real_array_parity_accepted") is False
        and contract.get("mask_semantics_qualified") is False,
        "unsupported reference contract",
    )
    platforms = object_field(contract, "platforms")
    require(set(platforms) == set(PLATFORMS), "unsupported platform set")
    for name, (manifest, rows) in PLATFORMS.items():
        entry = object_field(platforms, name)
        require(entry.get("manifest") == manifest and entry.get("rows") == rows, "manifest differs")
        require(type(entry["rows"]) is int, "invalid row count")
        for kind, suffix in ASSETS.items():
            pin = object_field(entry, kind)
            require(pin.get("path") == f"{name}/{name}.{suffix}", "unsupported asset path")
            size = pin.get("bytes")
            require(type(size) is int and 0 < size <= MAX_OBJECT_BYTES, "invalid pin size")
            for key, digits in (("sha256", 64), ("git_blob", 40)):
                value = pin.get(key)
                require(
                    isinstance(value, str)
                    and re.fullmatch(f"[0-9a-f]{{{digits}}}", value) is not None,
                    f"invalid {key} pin",
                )
    return contract


def checked_asset(path: Path, pin: dict[str, object]) -> str:
    """Bind Git provenance and the stronger existing SHA-256 to the same bytes."""
    sha256 = checked_file(path, pin)
    blob = hashlib.sha1(f"blob {path.stat().st_size}\0".encode(), usedforsecurity=False)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            blob.update(block)
    require(blob.hexdigest() == pin.get("git_blob"), "reference Git blob identity differs")
    return sha256


def fetch_asset(pin: dict[str, object], target: Path) -> str:
    """Never follow a redirect; cap every response, read, object and elapsed time."""
    size = cast(int, pin["bytes"])
    require(type(size) is int and 0 < size <= MAX_OBJECT_BYTES, "invalid download bound")
    url = BASE_URL + cast(str, pin["path"])
    deadline = time.monotonic() + TIMEOUT_SECONDS
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(url, timeout=30) as response, target.open("xb") as output:
        require(response.geturl() == url and response.getcode() == 200, "unexpected response")
        declared = response.headers.get("Content-Length")
        require(declared is None or declared == str(size), "response length differs")
        total = 0
        while True:
            require(time.monotonic() < deadline, "download deadline exceeded")
            chunk = response.read(min(CHUNK, size - total + 1))
            require(time.monotonic() < deadline, "download deadline exceeded")
            if not chunk:
                break
            total += len(chunk)
            require(total <= size, "download exceeds pinned size")
            output.write(chunk)
    return checked_asset(target, pin)


def table_rows(path: Path, header: list[str], rows: int) -> Iterator[list[str]]:
    """Limit uncompressed bytes, line length and row count before parsing fields."""
    require(type(rows) is int and 0 < rows <= MAX_ROWS, "invalid table row bound")
    total = 0
    with gzip.open(path, "rb") as stream:
        for index in range(rows + 2):
            raw = stream.readline(MAX_LINE_BYTES + 1)
            if not raw:
                require(index > 0, "empty table")
                return
            total += len(raw)
            require(total <= MAX_TSV_BYTES, "decompressed table exceeds byte bound")
            require(len(raw) <= MAX_LINE_BYTES and raw.endswith(b"\n"), "invalid or oversized line")
            fields = raw.decode("ascii").removesuffix("\n").removesuffix("\r").split("\t")
            if index == 0:
                require(fields == header, "table schema differs")
            else:
                require(index <= rows, "table exceeds row bound")
                require(len(fields) == len(header), "table width differs")
                yield fields


def canonical_cpg(name: str, full_id: str) -> str | None:
    """Recognize a documented identity grammar; never rewrite arbitrary strings."""
    if name == "EPIC":
        return full_id if CPG.fullmatch(full_id) is not None else None
    match = EPICV2_CPG.fullmatch(full_id)
    return match.group(1) if match is not None else None


def coordinate(fields: list[str]) -> Anchor | None:
    if fields == ["NA", "NA", "NA", "NA"]:
        return None
    chrom, start, strand, quality = fields
    require(re.fullmatch(r"chr[A-Za-z0-9_]+", chrom) is not None, "invalid chromosome")
    require(re.fullmatch(r"[0-9]{1,10}", start) is not None, "invalid coordinate")
    require(int(start) < 2**31 - 2 and strand in {"+", "-"}, "invalid anchor")
    require(re.fullmatch(r"[0-9]{1,3}", quality) is not None, "invalid mapQ")
    require(int(quality) <= 255, "mapQ exceeds bound")
    return chrom, int(start), strand


@dataclass(slots=True)
class Group:
    """Keep conflicts explicit; the first anchor is never an accepted representative."""

    anchor: Anchor | None
    channel: str
    count: int = 1
    unavailable: bool = False
    coordinate_conflict: bool = False
    strand_conflict: bool = False
    channel_conflict: bool = False
    other_positions: set[tuple[str, int]] | None = None

    def add(self, anchor: Anchor | None, channel: str) -> None:
        self.count += 1
        self.unavailable |= anchor is None
        self.channel_conflict |= self.channel != channel
        if self.anchor is not None and anchor is not None:
            self.coordinate_conflict |= self.anchor[:2] != anchor[:2]
            self.strand_conflict |= self.anchor[2] != anchor[2]
            if self.anchor[:2] != anchor[:2]:
                if self.other_positions is None:
                    self.other_positions = set()
                self.other_positions.add(anchor[:2])
        elif anchor is not None:
            self.anchor = anchor

    def positions(self) -> Iterator[tuple[str, int]]:
        if self.anchor is not None:
            yield self.anchor[:2]
        if self.other_positions is not None:
            yield from self.other_positions

    def disposition(self) -> str:
        if self.unavailable:
            return "unavailable"
        if self.coordinate_conflict:
            return "coordinate_conflict"
        if self.strand_conflict:
            return "strand_conflict"
        if self.channel_conflict:
            return "channel_conflict"
        return "consistent"


def mask_lineage(root: Path, name: str, pins: dict[str, object]) -> dict[str, object]:
    """Validate index structure and virtual offsets, without claiming mask semantics."""
    mask = root / f"{name}.hg38.mask.cm"
    index = root / f"{name}.hg38.mask.cm.idx"
    checked_asset(mask, object_field(pins, "mask"))
    checked_asset(index, object_field(pins, "mask_index"))
    require(index.stat().st_size <= MAX_INDEX_BYTES, "mask index exceeds bound")
    with mask.open("rb") as stream:
        signature = stream.read(18)
    require(
        signature[:4] == b"\x1f\x8b\x08\x04" and signature[12:16] == b"BC\x02\x00",
        "mask is not a BGZF source",
    )
    tracks: list[str] = []
    previous = -1
    for line in index.read_text(encoding="ascii").splitlines():
        fields = line.split("\t")
        require(len(fields) == 2, "invalid mask index width")
        track, raw_offset = fields
        require(re.fullmatch(r"M_[A-Za-z0-9_]+", track) is not None, "invalid mask track")
        require(track not in tracks and len(tracks) < 64, "duplicate or excess mask tracks")
        require(re.fullmatch(r"[0-9]{1,20}", raw_offset) is not None, "invalid virtual offset")
        offset = int(raw_offset)
        require(
            previous < offset < 2**64 and offset >> 16 < mask.stat().st_size, "bad virtual offset"
        )
        require(previous != -1 or offset == 0, "first mask offset differs")
        tracks.append(track)
        previous = offset
    require(set(Q_TRACKS) <= set(tracks), "required mask tracks missing")
    return {
        "tracks": tracks,
        "track_count": len(tracks),
        "offset_encoding": "BGZF virtual offset (compressed byte offset << 16 | block offset)",
        "index_structure_qualified": True,
        "mask_bits_decoded": False,
        "mask_row_count_checked": False,
        "mask_semantics_qualified": False,
        "masks_applied": False,
        "extension_lineage": "provider extension file excludes M_general-masked probes",
        "extension_mask_exclusion_recomputed": False,
    }


def platform_census(
    root: Path, name: str, pins: dict[str, object]
) -> tuple[dict[str, object], dict[str, Group]]:
    require(name in PLATFORMS, "unknown platform")
    rows = cast(int, pins.get("rows"))
    require(type(rows) is int and 0 < rows <= MAX_ROWS, "invalid expected rows")
    hashes = {
        kind: checked_asset(root / f"{name}.{suffix}", object_field(pins, kind))
        for kind, suffix in ASSETS.items()
    }
    tables = (
        table_rows(root / f"{name}.ordering.tsv.gz", ["Probe_ID", "M", "U", "col"], rows),
        table_rows(
            root / f"{name}.hg38.coord.tsv.gz", ["CpG_chrm", "CpG_beg", "strand", "mapQ"], rows
        ),
        table_rows(root / f"{name}.typeI_ext.tsv.gz", ["ext"], rows),
    )
    identities: set[str] = set()
    groups: dict[str, Group] = {}
    identity_hash, lineage_hash = hashlib.sha256(), hashlib.sha256()
    kinds: Counter[str] = Counter()
    channels: Counter[str] = Counter()
    chromosomes: Counter[str] = Counter()
    mapping: Counter[str] = Counter()
    extensions: Counter[str] = Counter()
    mapq: Counter[str] = Counter()
    count = 0
    for ordering, coords, extension in zip_longest(*tables):
        require(
            ordering is not None and coords is not None and extension is not None,
            "companion length differs",
        )
        order = cast(list[str], ordering)
        coord = cast(list[str], coords)
        ext = cast(list[str], extension)[0]
        full_id, methylated, unmethylated, channel = order
        require(
            re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", full_id) is not None, "invalid literal probe ID"
        )
        require(full_id not in identities, "duplicate full probe ID")
        identities.add(full_id)
        require(channel in {"2", "G", "R"}, "invalid probe channel")
        require(
            unmethylated.isascii() and unmethylated.isdecimal() and int(unmethylated) > 0,
            "invalid U address",
        )
        require(
            methylated == "NA"
            if channel == "2"
            else methylated.isascii() and methylated.isdecimal() and int(methylated) > 0,
            "invalid M address",
        )
        require(ext in {".", "C", "T"}, "invalid extension annotation")
        require(channel != "2" or ext == ".", "extension assigned to a type-II probe")
        anchor = coordinate(coord)
        base = canonical_cpg(name, full_id)
        if base is not None:
            kinds["recognized_cpg"] += 1
            if base in groups:
                groups[base].add(anchor, channel)
            else:
                groups[base] = Group(anchor, channel, unavailable=anchor is None)
        else:
            kind = full_id[:2] if full_id[:2] in {"ch", "rs", "nv"} else "other"
            kinds["unrecognized_cpg_like" if full_id.startswith("cg") else kind] += 1
        channels[channel] += 1
        extensions[ext] += 1
        chromosomes[coord[0]] += 1
        mapq[coord[3]] += 1
        mapping[
            "unmapped"
            if anchor is None
            else "autosomal"
            if anchor[0] in AUTOSOMES
            else "other_contig"
        ] += 1
        identity_hash.update((full_id + "\n").encode("ascii"))
        lineage_hash.update(("\t".join([*order, base or "NA", *coord, ext]) + "\n").encode("ascii"))
        count += 1
    require(
        count == rows and bool(groups), "reference universe differs or contains no recognized CpGs"
    )
    group_counts = Counter(group.disposition() for group in groups.values())
    require(sum(kinds.values()) == count == sum(mapping.values()), "row denominator not conserved")
    require(
        sum(group.count for group in groups.values()) == kinds["recognized_cpg"],
        "CpG denominator not conserved",
    )
    return {
        "full_probe_rows": count,
        "distinct_full_ids": len(identities),
        "ordered_full_ids_sha256": identity_hash.hexdigest(),
        "ordered_full_row_lineage_sha256": lineage_hash.hexdigest(),
        "row_lineage_columns": [
            "Probe_ID",
            "M",
            "U",
            "col",
            "recognized_cpg_id",
            "CpG_chrm",
            "CpG_beg",
            "strand",
            "mapQ",
            "ext",
        ],
        "input_sha256": hashes,
        "probe_kinds": dict(sorted(kinds.items())),
        "channels": dict(sorted(channels.items())),
        "chromosomes": dict(sorted(chromosomes.items())),
        "mapping": dict(sorted(mapping.items())),
        "mapQ": dict(sorted(mapq.items())),
        "extension": dict(sorted(extensions.items())),
        "distinct_recognized_cpg_groups": len(groups),
        "replicate_groups": sum(group.count > 1 for group in groups.values()),
        "replicate_extra_rows": kinds["recognized_cpg"] - len(groups),
        "group_dispositions": dict(sorted(group_counts.items())),
        "group_disposition_precedence": [
            "unavailable",
            "coordinate_conflict",
            "strand_conflict",
            "channel_conflict",
            "consistent",
        ],
        "group_conflict_flags": {
            key: sum(bool(getattr(g, key)) for g in groups.values())
            for key in ["unavailable", "coordinate_conflict", "strand_conflict", "channel_conflict"]
        },
        "mask_lineage": mask_lineage(root, name, pins),
    }, groups


def compare_groups(left: dict[str, Group], right: dict[str, Group]) -> dict[str, object]:
    """Conserve the common CpG universe; no replicate or duplicate picks a winner."""
    anchors = [
        Counter(position for g in groups.values() for position in g.positions())
        for groups in (left, right)
    ]
    common = left.keys() & right.keys()
    counts = Counter(
        {
            key: 0
            for key in [
                "replicate_conflict",
                "unavailable",
                "coordinate_conflict",
                "strand_conflict",
                "channel_conflict",
                "duplicate_anchor",
                "same_unique_anchor",
            ]
        }
    )
    for identity in common:
        a, b = left[identity], right[identity]
        if a.unavailable or b.unavailable:
            status = "unavailable"
        elif a.disposition() != "consistent" or b.disposition() != "consistent":
            status = "replicate_conflict"
        else:
            aa, bb = cast(Anchor, a.anchor), cast(Anchor, b.anchor)
            if aa[:2] != bb[:2]:
                status = "coordinate_conflict"
            elif aa[2] != bb[2]:
                status = "strand_conflict"
            elif a.channel != b.channel:
                status = "channel_conflict"
            elif anchors[0][aa[:2]] > 1 or anchors[1][bb[:2]] > 1:
                status = "duplicate_anchor"
            else:
                status = "same_unique_anchor"
        counts[status] += 1
    require(sum(counts.values()) == len(common), "comparison denominator not conserved")
    return {
        "EPIC_cpg_groups": len(left),
        "EPICv2_cpg_groups": len(right),
        "common_cpg_groups": len(common),
        "EPIC_only": len(left) - len(common),
        "EPICv2_only": len(right) - len(common),
        "dispositions": dict(counts),
        "disposition_precedence": [
            "unavailable",
            "replicate_conflict",
            "coordinate_conflict",
            "strand_conflict",
            "channel_conflict",
            "duplicate_anchor",
            "same_unique_anchor",
        ],
        "anchor_universe": "all explicit hg38 contigs; zero-based start plus strand; no mapQ or mask filtering",
        "duplicate_anchor_policy": "different CpG groups occupying the same chromosome/start, including conflicting groups and regardless of strand; repeat members at one position do not inflate this count",
        "replicates_collapsed": False,
        "masks_applied": False,
        "scientific_admitted": False,
    }


def qualify(contract_path: Path, output: Path) -> int:
    started = time.monotonic()
    receipt: dict[str, object] = {
        "schema_version": 1,
        "contract_id": "epic-platform-reference-v1",
        "status": "failed",
        "generated_utc": datetime.now(UTC).isoformat(),
        "reference_revision": REVISION,
        "source_revision": git(ROOT, "rev-parse", "HEAD"),
        "driver_sha256": digest(Path(__file__)),
        "helper_sha256": {
            name: digest(Path(__file__).with_name(name))
            for name in ["acquisition_batch.py", "qualify_limma.py", "qualify_preprocessing.py"]
        },
        "python": platform.python_version(),
        "mask_semantics_qualified": False,
        "real_array_parity_accepted": False,
        "scientific_admitted": False,
        "raw_reference_files_retained": False,
        "limits": {
            "max_object_bytes": MAX_OBJECT_BYTES,
            "max_decompressed_table_bytes": MAX_TSV_BYTES,
            "max_line_bytes": MAX_LINE_BYTES,
            "max_rows": MAX_ROWS,
            "object_deadline_seconds": TIMEOUT_SECONDS,
            "max_socket_block_seconds": 30,
        },
    }
    result = 1
    try:
        contract = load_contract(contract_path)
        receipt["contract_sha256"] = digest(contract_path)
        pins = object_field(contract, "platforms")
        summaries: dict[str, object] = {}
        groups: dict[str, dict[str, Group]] = {}
        receipt["platforms"] = summaries
        with tempfile.TemporaryDirectory(prefix="epic-reference-") as folder:
            root = Path(folder)
            for name in PLATFORMS:
                entry = object_field(pins, name)
                for kind, suffix in ASSETS.items():
                    fetch_asset(object_field(entry, kind), root / f"{name}.{suffix}")
                summaries[name], groups[name] = platform_census(root, name, entry)
            receipt["comparison"] = compare_groups(groups["EPIC"], groups["EPICv2"])
        receipt["status"] = "passed_reference_structure_only"
        result = 0
    except Exception as error:
        receipt["error_type"] = type(error).__name__
        receipt["error"] = str(error)
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
        receipt["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, default=CONTRACT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return qualify(args.contract, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
