#!/usr/bin/env python3
"""Bounded EPIC/EPICv2 reference census; retain aggregates, never raw annotations.

Positional companions are joined only after checking their exact immutable pins.
Every full identifier contributes to the lineage hash. Recognized CpG suffixes
form groups without choosing a representative or inferring a genomic position.
The optional pinned native route decodes masks and checks their complete row
space without array samples. It does not establish real-array or R parity.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import resource
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.request
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from itertools import zip_longest
from pathlib import Path
from typing import cast

from acquisition_batch import NoRedirect
from qualify_limma import digest, git, read_object, require
from qualify_preprocessing import Q_TRACKS, check_source, checked_file, object_field, open_reference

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
NATIVE_TIMEOUT_SECONDS = 180
NATIVE_MEMORY_BYTES = 1024 * 1024 * 1024
NATIVE_LINE_BYTES = 4096
NATIVE_REVISION = "f6713747181764e0b7a97b64c3c0d52ab9d82703"
YAME_REVISION = "e1e7b38e9f3b67981a78b1116e7312864677d69d"
NATIVE_DRIVER = ROOT / "scripts/tests/epic_native_reference.c"
ORDER_HEADER = ["Probe_ID", "M", "U", "col"]
COORD_HEADER = ["CpG_chrm", "CpG_beg", "strand", "mapQ"]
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
    response = open_reference(opener, url, deadline)
    with response, target.open("xb") as output:
        require(response.url == url and response.status == 200, "unexpected response")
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


def table_rows(
    path: Path, header: list[str], rows: int, *, compressed: bool = True
) -> Iterator[list[str]]:
    """Limit uncompressed bytes, line length and row count before parsing fields."""
    require(type(rows) is int and 0 < rows <= MAX_ROWS, "invalid table row bound")
    total = 0
    line_bound = MAX_LINE_BYTES if compressed else NATIVE_LINE_BYTES
    with gzip.open(path, "rb") if compressed else path.open("rb") as stream:
        for index in range(rows + 2):
            raw = stream.readline(line_bound + 1)
            if not raw:
                require(index > 0, "empty table")
                return
            total += len(raw)
            require(total <= MAX_TSV_BYTES, "decompressed table exceeds byte bound")
            require(len(raw) <= line_bound and raw.endswith(b"\n"), "invalid or oversized line")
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


def native_limits(*, sanitizers: bool = False) -> None:
    """Apply process limits before executing any native reader or adapter."""
    if not sanitizers:
        resource.setrlimit(resource.RLIMIT_AS, (NATIVE_MEMORY_BYTES, NATIVE_MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_SECONDS, TIMEOUT_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_TSV_BYTES, MAX_TSV_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def native_command(
    command: list[str], work: Path, output: Path, commands: list[dict[str, object]]
) -> None:
    """Bound native output on disk, not in a captured Python string."""
    error_path = output.with_suffix(output.suffix + ".stderr")
    sanitizers = os.environ.get("RARE_C_SANITIZERS") == "1" and Path(command[0]).name in {
        "epic-native-reference",
        "sesame",
    }
    require(not sanitizers or platform.system() == "Linux", "sanitizer route requires Linux")
    evidence: dict[str, object] = {"command": command, "status": "failed"}
    environment = {**os.environ, "LC_ALL": "C", "YAME_DATA_HOME": str(work / "empty-assets")}
    if sanitizers:
        # Reserve ASan shadow address space while retaining the 1 GiB physical
        # memory budget, CPU, wall-time and output limits for instrumented tools.
        environment.update(
            ASAN_OPTIONS="halt_on_error=1:abort_on_error=0:exitcode=86:detect_leaks=0:hard_rss_limit_mb=1024",
            UBSAN_OPTIONS="halt_on_error=1:exitcode=87:print_stacktrace=1",
        )
        evidence["memory_limit_mechanism"] = "asan_hard_rss_limit"
    commands.append(evidence)
    started = time.monotonic()
    try:
        with output.open("xb") as stdout, error_path.open("xb") as stderr:
            result = subprocess.run(
                command,
                cwd=work,
                stdout=stdout,
                stderr=stderr,
                stdin=subprocess.DEVNULL,
                timeout=NATIVE_TIMEOUT_SECONDS,
                check=False,
                preexec_fn=partial(native_limits, sanitizers=True) if sanitizers else native_limits,
                env=environment,
            )
        evidence["returncode"] = result.returncode
        require(error_path.stat().st_size <= CHUNK, "native stderr exceeds bound")
        require(output.stat().st_size <= MAX_TSV_BYTES, "native output exceeds bound")
        evidence["stderr_excerpt"] = error_path.read_text(encoding="utf-8", errors="replace")[:2048]
        require(result.returncode == 0, f"native command failed: {command[0]}")
        evidence["status"] = "passed"
    finally:
        evidence["elapsed_seconds"] = round(time.monotonic() - started, 3)
        for key, path in (("stdout", output), ("stderr", error_path)):
            if path.is_file():
                evidence[f"{key}_bytes"] = path.stat().st_size
                evidence[f"{key}_sha256"] = digest(path)


def prepare_native(
    checkout: Path, contract: dict[str, object], work: Path, evidence: dict[str, object]
) -> Path:
    """Link a tiny caller to the existing unchanged native implementation."""
    pin = object_field(contract, "native_reference")
    require(
        pin.get("source_revision") == NATIVE_REVISION
        and pin.get("yame_revision") == YAME_REVISION
        and pin.get("source_repository") == "https://github.com/zhou-lab/sesame.git",
        "unsupported native source pins",
    )
    check_source(checkout, pin)
    evidence.update(
        source_revision=NATIVE_REVISION,
        yame_revision=YAME_REVISION,
        source_repository=pin["source_repository"],
        license=pin["license"],
        build_command=["make", "-j2", "sesame"],
        build_requirement="caller builds clean pinned checkout with the unchanged upstream Makefile",
        driver_source_sha256=digest(NATIVE_DRIVER),
    )
    evidence["license_sha256"] = {
        key: checked_file(checkout / key, object_field(pin, key))
        for key in ("LICENSE", "YAME/LICENSE")
    }
    evidence["source_file_sha256"] = {
        key: digest(checkout / key)
        for key in (
            "Makefile",
            "include/sesame.h",
            "src/mask.c",
            "src/index.c",
            "src/describe.c",
            "src/qc.c",
            "YAME/Makefile",
            "YAME/src/unpack.c",
            "YAME/src/cdata.h",
        )
    }
    executables = {"sesame": checkout / "sesame", "yame": checkout / "YAME/yame"}
    require(
        all(path.is_file() and not path.is_symlink() for path in executables.values()),
        "native executables missing or symlinked",
    )
    evidence["binary_sha256"] = {key: digest(path) for key, path in executables.items()}
    objects = sorted(checkout.glob("src/*.o"))
    require(
        {path.stem for path in objects} == {path.stem for path in checkout.glob("src/*.c")}
        and bool(objects)
        and all(not path.is_symlink() for path in objects),
        "native object set differs",
    )
    evidence["linked_object_sha256"] = {path.name: digest(path) for path in objects}
    commands: list[dict[str, object]] = []
    evidence["commands"] = commands
    config = work / "native-libs.txt"
    native_command([str(checkout / "YAME/yame-config"), "--libs"], work, config, commands)
    require(config.stat().st_size <= 8192, "native linker configuration exceeds bound")
    compiler = shutil.which("cc")
    require(compiler is not None, "C compiler unavailable")
    sanitizers = os.environ.get("RARE_C_SANITIZERS") == "1"
    require(not sanitizers or platform.system() == "Linux", "sanitizer route requires Linux")
    sanitizer_flags = (
        ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
        if sanitizers
        else []
    )
    evidence["sanitizer_flags"] = sanitizer_flags
    if sanitizers:
        evidence["build_requirement"] = (
            "caller builds clean pinned checkout with the unchanged upstream Makefile; "
            "SeSAMe objects require the recorded sanitizer flags; YAME remains uninstrumented"
        )
        evidence["build_command"] = [
            "make",
            "CURL=0",
            "-j2",
            "sesame",
            "EXTRA_CFLAGS=" + " ".join(sanitizer_flags),
            "EXTRA_LDFLAGS=" + " ".join(sanitizer_flags),
        ]
        evidence["leak_detection"] = False
    driver = work / "epic-native-reference"
    native_command(
        [
            cast(str, compiler),
            "-O2",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            *sanitizer_flags,
            "-I",
            str(checkout / "include"),
            str(NATIVE_DRIVER),
            *[str(path) for path in objects],
            *shlex.split(config.read_text(encoding="ascii")),
            "-o",
            str(driver),
        ],
        work,
        work / "native-build.txt",
        commands,
    )
    evidence["adapter_binary_sha256"] = digest(driver)
    evidence["compiler_path"] = compiler
    return driver


def receive_native_rows(
    root: Path, name: str, rows: int, tracks: list[str], paths: dict[str, Path]
) -> dict[str, object]:
    """Compare every decoded cell and literal positional identity; conserve rows."""
    tables = (
        table_rows(root / f"{name}.ordering.tsv.gz", ORDER_HEADER, rows),
        table_rows(root / f"{name}.hg38.coord.tsv.gz", COORD_HEADER, rows),
        table_rows(root / f"{name}.typeI_ext.tsv.gz", ["ext"], rows),
        table_rows(paths["yame"], tracks, rows, compressed=False),
        table_rows(paths["named_mask"], [*ORDER_HEADER, *tracks], rows, compressed=False),
        table_rows(
            paths["named_coordinates"], [*ORDER_HEADER, *COORD_HEADER], rows, compressed=False
        ),
        table_rows(paths["api"], ["Probe_ID", "Q", "ext_code"], rows, compressed=False),
    )
    track_hashes = [hashlib.sha256() for _ in tracks]
    counts = [0] * len(tracks)
    q_indices = [tracks.index(track) for track in Q_TRACKS]
    general_index = tracks.index("M_general")
    q_hash, full_hash = hashlib.sha256(), hashlib.sha256()
    relationships: Counter[str] = Counter(
        {key: 0 for key in ("both", "Q_only", "M_general_only", "neither")}
    )
    extension_codes: Counter[str] = Counter()
    count = 0
    for group in zip_longest(*tables):
        require(all(item is not None for item in group), "native companion length differs")
        order, coords, ext, bits, named, named_coords, api = cast(tuple[list[str], ...], group)
        require(all(bit in {"0", "1"} for bit in bits), "native mask is not binary")
        require(named == [*order, *bits], "native mask row or literal identity differs")
        require(
            named_coords == [*order, *coords], "native coordinate row or literal identity differs"
        )
        q = int(any(bits[index] == "1" for index in q_indices))
        require(ext[0] in {".", "C", "T"}, "invalid source extension")
        code = {".": "0", "C": "1", "T": "2"}[ext[0]]
        require(api == [order[0], str(q), code], "native Q, extension code or identity differs")
        general = bits[general_index] == "1"
        require(not general or ext == ["."], "M_general extension exclusion differs")
        for index, bit in enumerate(bits):
            counts[index] += bit == "1"
            track_hashes[index].update((bit + "\n").encode("ascii"))
        relationships[
            "both"
            if q and general
            else "Q_only"
            if q
            else "M_general_only"
            if general
            else "neither"
        ] += 1
        extension_codes[code] += 1
        q_hash.update(f"{q}\n".encode("ascii"))
        full_hash.update(
            ("\t".join([*order, *coords, ext[0], *bits, str(q)]) + "\n").encode("ascii")
        )
        count += 1
    require(count == rows == sum(relationships.values()), "native row denominator differs")
    return {
        "status": "passed_native_reference_receiving_only",
        "full_probe_rows": count,
        "track_count": len(tracks),
        "tracks": {
            track: {
                "rows": count,
                "set_rows": counts[index],
                "ordered_bits_sha256": track_hashes[index].hexdigest(),
            }
            for index, track in enumerate(tracks)
        },
        "bit_hash_encoding": "ASCII 0 or 1 followed by LF for each ordering row",
        "ordered_full_reference_and_mask_sha256": full_hash.hexdigest(),
        "full_lineage_columns": [*ORDER_HEADER, *COORD_HEADER, "ext", *tracks, "Q"],
        "native_Q": {
            "tracks": list(Q_TRACKS),
            "rows": count,
            "set_rows": relationships["both"] + relationships["Q_only"],
            "ordered_bits_sha256": q_hash.hexdigest(),
            "matches_yame_selected_track_union": True,
        },
        "Q_vs_M_general": dict(relationships),
        "Q_equals_M_general": relationships["Q_only"] + relationships["M_general_only"] == 0,
        "extension_codes": dict(sorted(extension_codes.items())),
        "extension_mask_exclusion_recomputed": True,
        "native_ordering_coordinates_extension_received": True,
        "mask_bits_decoded": True,
        "mask_row_count_checked": True,
        "native_mask_receiving_qualified": True,
        "mask_semantics_qualified": False,
        "masks_applied_to_array": False,
        "real_array_parity_accepted": False,
        "scientific_admitted": False,
        "limitation": "SeSAMe and YAME share the pinned codec. This tests native positional receiving and Q selection, not an independent decoder, R-mask concordance or array preprocessing.",
    }


def native_census(
    root: Path,
    name: str,
    pins: dict[str, object],
    checkout: Path,
    driver: Path,
    commands: list[dict[str, object]],
) -> dict[str, object]:
    lineage = mask_lineage(root, name, pins)
    tracks = cast(list[str], lineage["tracks"])
    require("M_general" in tracks, "M_general track missing")
    mask = root / f"{name}.hg38.mask.cm"
    ordering = root / f"{name}.ordering.tsv.gz"
    coords = root / f"{name}.hg38.coord.tsv.gz"
    extension = root / f"{name}.typeI_ext.tsv.gz"
    paths = {
        key: root / f"{name}.native-{key}.tsv"
        for key in ("yame", "named_mask", "named_coordinates", "api")
    }
    exports = {
        "yame": [
            str(checkout / "YAME/yame"),
            "unpack",
            "-C",
            "-c",
            "-s",
            "65536",
            str(mask),
            *tracks,
        ],
        "named_mask": [
            str(checkout / "sesame"),
            "describe-probe",
            "--platform",
            str(ordering),
            "--with",
            "M,U,col",
            "--all",
            str(mask),
        ],
        "named_coordinates": [
            str(checkout / "sesame"),
            "describe-probe",
            "--platform",
            str(ordering),
            "--with",
            "M,U,col",
            str(coords),
        ],
        "api": [str(driver), name, str(ordering), str(mask), str(extension), str(pins["rows"])],
    }
    for key, command in exports.items():
        native_command(command, root, paths[key], commands)
    return receive_native_rows(root, name, cast(int, pins["rows"]), tracks, paths)


def qualify(contract_path: Path, output: Path, native_checkout: Path | None = None) -> int:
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
        "native_mask_receiving_qualified": False,
        "limits": {
            "max_object_bytes": MAX_OBJECT_BYTES,
            "max_decompressed_table_bytes": MAX_TSV_BYTES,
            "max_line_bytes": MAX_LINE_BYTES,
            "max_rows": MAX_ROWS,
            "object_deadline_seconds": TIMEOUT_SECONDS,
            "max_socket_block_seconds": 30,
            "native_process_memory_bytes": NATIVE_MEMORY_BYTES,
            "native_process_cpu_seconds": TIMEOUT_SECONDS,
            "native_process_wall_seconds": NATIVE_TIMEOUT_SECONDS,
            "native_output_file_bytes": MAX_TSV_BYTES,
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
            native_evidence: dict[str, object] = {}
            driver = None
            if native_checkout is not None:
                native_checkout = native_checkout.absolute()
                receipt["native_execution"] = native_evidence
                driver = prepare_native(native_checkout, contract, root, native_evidence)
            for name in PLATFORMS:
                entry = object_field(pins, name)
                for kind, suffix in ASSETS.items():
                    fetch_asset(object_field(entry, kind), root / f"{name}.{suffix}")
                summary, groups[name] = platform_census(root, name, entry)
                summaries[name] = summary
                if native_checkout is not None and driver is not None:
                    summary["native_reference"] = native_census(
                        root,
                        name,
                        entry,
                        native_checkout,
                        driver,
                        cast(list[dict[str, object]], native_evidence["commands"]),
                    )
                    object_field(summary, "mask_lineage").update(
                        mask_bits_decoded=True,
                        mask_row_count_checked=True,
                        extension_mask_exclusion_recomputed=True,
                        native_mask_receiving_qualified=True,
                    )
            receipt["comparison"] = compare_groups(groups["EPIC"], groups["EPICv2"])
            if native_checkout is not None:
                check_source(native_checkout, object_field(contract, "native_reference"))
                require(
                    native_evidence["binary_sha256"]
                    == {
                        "sesame": digest(native_checkout / "sesame"),
                        "yame": digest(native_checkout / "YAME/yame"),
                    },
                    "native executables changed during receiving",
                )
                receipt["native_mask_receiving_qualified"] = True
        receipt["status"] = (
            "passed_native_reference_receiving_only"
            if native_checkout is not None
            else "passed_reference_structure_only"
        )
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
    parser.add_argument("--native-checkout", type=Path)
    args = parser.parse_args()
    return qualify(args.contract, args.output, args.native_checkout)


if __name__ == "__main__":
    raise SystemExit(main())
