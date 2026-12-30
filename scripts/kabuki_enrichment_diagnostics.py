"""Private descriptive diagnostics for already-qualified empirical exchanges.

This adapter reads existing native and independent-recurrence outputs. It never
recalculates BH, changes their values, selects a replacement, or emits public data.
The caller owns same-job input, runtime, source and exchange qualification.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_LINE_BYTES = 4096
MAX_ROWS = 100_000
MAX_OUTPUT_BYTES = 256 * 1024
FAMILIES = ("primary", "sensitivity")
COLLECTIONS = ("GO", "Reactome")
FILES = (
    "metadata.tsv",
    "set-index.tsv",
    "set-intermediates.tsv",
    "sha256sums.txt",
    "rust-tail-diagnostics.tsv",
    "rust-recurrence-family.tsv",
    "summary.json",
)
INDEX = ("collection", "set_id", "source_genes", "eligible_genes", "disposition")
INTERMEDIATES = (
    "collection",
    "set_id",
    "disposition",
    "N",
    "fractional_DE",
    "native_integer_DE",
    "draws",
    "pwf_inside",
    "pwf_outside",
    "odds",
    "raw_p",
    "received_p",
    "raw_fdr",
    "received_fdr",
)
TAILS = (
    "collection",
    "set_id",
    "native_raw_p",
    "native_received_p",
    "recurrence_p",
    "precise_native_p",
    "native_fallback",
    "recurrence_status",
)
RECURRENCE = ("collection", "set_id", "recurrence_fdr", "status")
IDENTITY = ("source_revision", "source_tree", "run_id", "run_attempt", "contract_sha256")
DECISIONS = ("scientific_admission", "replacement", "production_adoption", "publication")
SUMMARY_COUNTS = (
    "numeric_comparisons",
    "tested_sets",
    "empty_sets_retained",
    "diagnostic_terms",
    "diagnostic_errors",
    "native_tail_mismatches",
    "precise_tail_mismatches",
    "diagnostic_bh_mismatches",
    "diagnostic_decision_changes",
    "native_exact_zero_fallbacks",
    "native_urn_cases",
    "native_urn_mismatches",
    "native_urn_errors",
)
Record = dict[str, Any]


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("invalid private enrichment diagnostics input")


def _mapping(value: object) -> Record:
    _require(isinstance(value, dict))
    return cast(Record, value)


def _matches(value: object, pattern: str) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _hash(value: object) -> str:
    _require(_matches(value, r"[0-9a-f]{64}"))
    return cast(str, value)


def _count(value: object) -> int:
    _require(type(value) is int or _matches(value, r"0|[1-9][0-9]{0,9}"))
    number = int(cast(int | str, value))
    _require(0 <= number <= 1_000_000_000)
    return number


def _number(value: object) -> float:
    _require(
        type(value) in (int, float)
        or _matches(value, r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
    )
    try:
        number = float(cast(int | float | str, value))
    except (ValueError, OverflowError):
        raise ValueError("invalid diagnostics number") from None
    _require(math.isfinite(number))
    return number


def _probability(value: object) -> float:
    number = _number(value)
    _require(0 <= number <= 1)
    return number


def _near(left: float, right: float) -> bool:
    return math.isclose(left, right, abs_tol=1e-12, rel_tol=1e-12)


def _average_ranks(values: list[int | float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    first = 0
    while first < len(order):
        last = first + 1
        while last < len(order) and values[order[last]] == values[order[first]]:
            last += 1
        rank = (first + 1 + last) / 2
        for position in range(first, last):
            ranks[order[position]] = rank
        first = last
    return ranks


def spearman(left: Sequence[int | float | None], right: Sequence[int | float | None]) -> Record:
    """Describe complete paired ranks; missing values never shrink the family."""
    _require(len(left) == len(right) and len(left) <= MAX_ROWS)
    for vector in (left, right):
        for value in vector:
            _require(value is None or type(value) in (float, int))
            if value is not None:
                _number(value)
    paired = sum(a is not None and b is not None for a, b in zip(left, right, strict=True))
    result: Record = {
        "status": "undefined",
        "reason": "fewer_than_two_pairs",
        "terms": len(left),
        "available_pairs": paired,
        "rho": None,
    }
    if paired != len(left):
        result.update(status="unavailable", reason="incomplete_pairs")
    elif paired >= 2:
        # Preserve exact integer distinctions during ordering and tie detection.
        x = _average_ranks([cast(int | float, value) for value in left])
        y = _average_ranks([cast(int | float, value) for value in right])
        center = (paired + 1) / 2
        dx, dy = [v - center for v in x], [v - center for v in y]
        sx, sy = math.fsum(v * v for v in dx), math.fsum(v * v for v in dy)
        if sx == 0 or sy == 0:
            result["reason"] = "constant_vector"
        else:
            rho = math.fsum(a * b for a, b in zip(dx, dy, strict=True)) / math.sqrt(sx * sy)
            _require(math.isfinite(rho) and -1 <= rho <= 1)
            result.update(status="computed", reason=None, rho=rho)
    return result


def _private_directory(path: Path) -> None:
    _require(path.is_absolute() and path.resolve(strict=True) == path)
    info = path.lstat()
    _require(stat.S_ISDIR(info.st_mode) and not stat.S_IMODE(info.st_mode) & 0o077)


def _read(path: Path, expected: Record) -> bytes:
    _require(expected.keys() == {"bytes", "sha256"} and type(expected["bytes"]) is int)
    size = _count(expected["bytes"])
    _require(0 < size <= MAX_FILE_BYTES)
    wanted = _hash(expected["sha256"])
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and not stat.S_IMODE(info.st_mode) & 0o077)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        actual = os.fstat(stream.fileno())
        _require(stat.S_ISREG(actual.st_mode) and actual.st_size == size)
        _require(not stat.S_IMODE(actual.st_mode) & 0o077)
        raw = stream.read(size + 1)
    _require(len(raw) == size and hashlib.sha256(raw).hexdigest() == wanted)
    return raw


def _lines(raw: bytes) -> list[str]:
    encoded = raw.splitlines()
    _require(0 < len(encoded) <= MAX_ROWS + 1)
    _require(all(0 < len(line) <= MAX_LINE_BYTES for line in encoded))
    return [line.decode("utf-8") for line in encoded]


def _tsv(raw: bytes, header: Sequence[str]) -> list[list[str]]:
    lines = _lines(raw)
    _require(lines[0].split("\t") == list(header))
    rows = [line.split("\t") for line in lines[1:]]
    _require(all(len(row) == len(header) for row in rows))
    return rows


def _unique_json(fields: list[tuple[str, object]]) -> Record:
    result = dict(fields)
    _require(len(result) == len(fields))
    return result


def _record(raw: bytes) -> Record:
    _require(len(raw) <= 64 * 1024)
    value: object = json.loads(raw, object_pairs_hook=_unique_json)
    _require(isinstance(value, dict))
    return cast(Record, value)


def _source_identity(value: Record) -> dict[str, str]:
    value = _mapping(value)
    _require(value.keys() == set(IDENTITY))
    for key in IDENTITY:
        pattern = (
            r"[1-9][0-9]{0,19}"
            if key.startswith("run_")
            else (r"[0-9a-f]{64}" if key == "contract_sha256" else r"[0-9a-f]{40}")
        )
        _require(_matches(value[key], pattern))
    return {key: cast(str, value[key]) for key in IDENTITY}


def _expected(value: Record) -> Record:
    value = _mapping(value)
    _require(
        value.keys()
        == {
            "generator_sha256",
            "universe_sha256",
            "foreground_sha256",
            "tested",
            "selected",
            "files",
        }
    )
    result: Record = {
        key: _hash(value[key])
        for key in ("generator_sha256", "universe_sha256", "foreground_sha256")
    }
    for key in ("tested", "selected"):
        _require(type(value[key]) is int)
        result[key] = _count(value[key])
    _require(0 < result["tested"] and result["selected"] <= result["tested"])
    _require(isinstance(value["files"], dict) and value["files"].keys() == set(FILES))
    pins: dict[str, Record] = {}
    for name in FILES:
        pin = value["files"][name]
        _require(isinstance(pin, dict) and pin.keys() == {"bytes", "sha256"})
        _require(type(pin["bytes"]) is int)
        size = _count(pin["bytes"])
        _require(0 < size <= MAX_FILE_BYTES)
        pins[name] = {"bytes": size, "sha256": _hash(pin["sha256"])}
    result["files"] = pins
    return result


def _metadata(raw: bytes, family: str, expected: Record) -> dict[str, str]:
    rows = _tsv(raw, ("key", "value"))
    values = {row[0]: row[1] for row in rows}
    _require(len(values) == len(rows) and len(rows) <= 128)
    required = {
        "schema": "kabuki-enrichment-exchange-v1",
        "input_family": family,
        "platform": "450K",
        "build": "hg19",
        "annotation_release": "IlluminaHumanMethylation450kanno.ilmn12.hg19@0.6.1",
        "reference_origin": "current_pinned_native",
        "original_source_qualified": "not_applicable",
        "native_family_received": "true",
        "scientific_admission": "false",
        "tested_probes": str(expected["tested"]),
        "selected_probes": str(expected["selected"]),
        **{
            key: expected[key]
            for key in ("generator_sha256", "universe_sha256", "foreground_sha256")
        },
    }
    _require(all(values.get(key) == value for key, value in required.items()))
    _hash(values.get("reactome_sha256"))
    _require(_matches(values.get("runtime_R"), r"4\.5\.[0-9]+"))
    _require(_matches(values.get("runtime_platform"), r"[A-Za-z0-9_.-]{1,128}"))
    return values


def _manifest(raw: bytes, expected: Record) -> None:
    _require(len(raw) <= 1024 * 1024)
    observed: dict[str, str] = {}
    for line in _lines(raw):
        parts = line.split("  ")
        _require(len(parts) == 2)
        digest, name = parts
        _hash(digest)
        _require(_matches(name, r"[A-Za-z0-9][A-Za-z0-9_.-]{0,255}") and name not in observed)
        observed[name] = digest
    for name in FILES[:3]:
        _require(observed.get(name) == expected["files"][name]["sha256"])


@dataclass
class Term:
    """An original set disposition and values; no derived BH denominator."""

    set_id: str
    source_genes: int
    eligible_genes: int
    native_p: float | None = None
    native_q: float | None = None
    raw_p: float | None = None
    rust_p: float | None = None
    rust_q: float | None = None

    @property
    def tested(self) -> bool:
        return self.eligible_genes > 0


@dataclass
class Family:
    metadata: dict[str, str]
    collections: dict[str, list[Term]]


def _collection_complete(rows: list[Term]) -> bool:
    return all(row.rust_p is not None and row.rust_q is not None for row in rows if row.tested)


def _summary(raw: bytes, family: str, collections: dict[str, list[Term]]) -> None:
    value = _record(raw)
    _require(
        value.keys()
        == {
            "schema",
            "input_family",
            "native_mapping_pwf_family_receiver",
            "qualified_fixture",
            "maximum_absolute_error",
            "diagnostic_native_tail_parity",
            "standalone_native_replacement_qualified",
            "scientific_admission",
            *SUMMARY_COUNTS,
        }
    )
    _require(value["schema"] == "kabuki-enrichment-comparison-summary-v1")
    _require(value["input_family"] == family and value["qualified_fixture"] == f"Kabuki_{family}")
    _require(value["native_mapping_pwf_family_receiver"] == "passed")
    _require(value["standalone_native_replacement_qualified"] is False)
    _require(value["scientific_admission"] is False)
    _require(type(value["diagnostic_native_tail_parity"]) is bool)
    _require(type(value["maximum_absolute_error"]) in (int, float))
    _require(_number(value["maximum_absolute_error"]) >= 0)
    for key in SUMMARY_COUNTS:
        _require(type(value[key]) is int)
        _count(value[key])
    rows = [row for collection in collections.values() for row in collection]
    tested = [row for row in rows if row.tested]
    _require(0 < len(tested) == value["tested_sets"] == value["diagnostic_terms"])
    _require(value["numeric_comparisons"] > 0)
    _require(value["empty_sets_retained"] == len(rows) - len(tested))
    _require(value["diagnostic_errors"] == sum(row.rust_p is None for row in tested))
    _require(
        value["native_tail_mismatches"]
        == sum(
            not _near(cast(float, row.native_p), row.rust_p)
            for row in tested
            if row.rust_p is not None
        )
    )
    complete = [
        row
        for group in collections.values()
        if _collection_complete(group)
        for row in group
        if row.tested
    ]
    _require(
        value["diagnostic_bh_mismatches"]
        == sum(not _near(cast(float, row.native_q), cast(float, row.rust_q)) for row in complete)
    )
    _require(
        value["diagnostic_decision_changes"]
        == sum(
            (cast(float, row.native_q) <= 0.05) != (cast(float, row.rust_q) <= 0.05)
            for row in complete
        )
    )
    if value["diagnostic_native_tail_parity"]:
        _require(all(value[key] == 0 for key in SUMMARY_COUNTS[4:] if key != "native_urn_cases"))


def _receive(folder: Path, family: str, expected: Record) -> Family:
    raw = {name: _read(folder / name, expected["files"][name]) for name in FILES}
    metadata = _metadata(raw["metadata.tsv"], family, expected)
    _manifest(raw["sha256sums.txt"], expected)
    collections: dict[str, list[Term]] = {name: [] for name in COLLECTIONS}
    ordered: list[tuple[str, Term]] = []
    seen: set[tuple[str, str]] = set()
    for collection, set_id, source, eligible, disposition in _tsv(raw["set-index.tsv"], INDEX):
        _require(
            collection in collections and _matches(set_id, r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}")
        )
        _require((collection, set_id) not in seen)
        seen.add((collection, set_id))
        row = Term(set_id, _count(source), _count(eligible))
        _require(row.eligible_genes <= row.source_genes)
        _require(disposition == ("tested" if row.tested else "no_gene_in_tested_universe"))
        collections[collection].append(row)
        ordered.append((collection, row))
    _require(all(collections.values()))
    intermediates = _tsv(raw["set-intermediates.tsv"], INTERMEDIATES)
    _require(len(intermediates) == len(ordered))
    for (collection, row), values in zip(ordered, intermediates, strict=True):
        _require(values[:2] == [collection, row.set_id])
        _require(_count(values[3]) == row.eligible_genes)
        _count(values[6])
        if not row.tested:
            _require(values[2] == "no_gene_in_tested_universe")
            _require(all(values[i] == "NA" for i in (4, 5, 7, 8, 9, 10, 11, 12, 13)))
            continue
        _require(values[2] == "tested")
        fractional, integer = _number(values[4]), _count(values[5])
        _require(fractional >= 0 and math.floor(fractional) == integer <= row.eligible_genes)
        _require(_number(values[7]) >= 0 and _number(values[8]) > 0 and _number(values[9]) > 0)
        row.raw_p = _number(values[10])
        _require(abs(row.raw_p - 1) <= 1e-12 if integer == 0 else 0 <= row.raw_p <= 1)
        row.native_p, row.native_q = _probability(values[11]), _probability(values[13])
        _probability(values[12])
    tested = [(collection, row) for collection, row in ordered if row.tested]
    tails = _tsv(raw["rust-tail-diagnostics.tsv"], TAILS)
    _require(len(tails) == len(tested))
    for (collection, row), values in zip(tested, tails, strict=True):
        _require(values[:2] == [collection, row.set_id])
        _require(_near(_number(values[2]), cast(float, row.raw_p)))
        _require(_near(_probability(values[3]), cast(float, row.native_p)))
        _number(values[5])
        _require(values[6] in ("true", "false"))
        if values[7] == "computed":
            row.rust_p = _probability(values[4])
        else:
            _require(values[4] == "NA" and _matches(values[7], r"[A-Za-z][A-Za-z0-9_]{0,63}"))
    recurrence = _tsv(raw["rust-recurrence-family.tsv"], RECURRENCE)
    _require(len(recurrence) == len(tested))
    complete = {
        name: all(row.rust_p is not None for row in group if row.tested)
        for name, group in collections.items()
    }
    for (collection, row), values in zip(tested, recurrence, strict=True):
        _require(values[:2] == [collection, row.set_id])
        if complete[collection]:
            _require(values[3] == "computed")
            row.rust_q = _probability(values[2])
        else:
            _require(values[2:] == ["NA", "error:incomplete_family"])
    _summary(raw["summary.json"], family, collections)
    return Family(metadata, collections)


def _compare(
    left_p: list[float | None],
    right_p: list[float | None],
    left_q: list[float | None],
    right_q: list[float | None],
    *,
    complete: bool,
) -> Record:
    probabilities: dict[str, Record] = {}
    significance: Record = {
        "status": "computed",
        "reason": None,
        "terms": len(left_q),
        "both": 0,
        "left_only": 0,
        "right_only": 0,
        "neither": 0,
    }
    if not complete:
        for name, left_values, right_values in (("p", left_p, right_p), ("q", left_q, right_q)):
            probabilities[name] = {
                "status": "unavailable",
                "reason": "incomplete_family",
                "rho": None,
                "terms": len(left_values),
                "available_pairs": sum(
                    a is not None and b is not None
                    for a, b in zip(left_values, right_values, strict=True)
                ),
            }
        significance.update(status="unavailable", reason="incomplete_family")
        significance.update(dict.fromkeys(("both", "left_only", "right_only", "neither")))
    else:
        probabilities = {"p": spearman(left_p, right_p), "q": spearman(left_q, right_q)}
        for left, right in zip(left_q, right_q, strict=True):
            _require(left is not None and right is not None)
            a, b = cast(float, left) <= 0.05, cast(float, right) <= 0.05
            key = "both" if a and b else "left_only" if a else "right_only" if b else "neither"
            significance[key] += 1
    return {**probabilities, "significance": significance}


def _within(rows: list[Term]) -> Record:
    tested = [row for row in rows if row.tested]
    return {
        "source_sets": len(rows),
        "tested_sets": len(tested),
        "untested_sets": len(rows) - len(tested),
        "native_received_vs_rust_recurrence": _compare(
            [row.native_p for row in tested],
            [row.rust_p for row in tested],
            [row.native_q for row in tested],
            [row.rust_q for row in tested],
            complete=_collection_complete(rows),
        ),
    }


def _between(primary: list[Term], sensitivity: list[Term]) -> Record:
    left, right = {row.set_id: row for row in primary}, {row.set_id: row for row in sensitivity}
    shared = left.keys() & right.keys()
    first = {row.set_id for row in primary if row.tested}
    second = {row.set_id for row in sensitivity if row.tested}
    tested_both = first & second
    common = [row.set_id for row in primary if row.set_id in tested_both]
    eligibility = {
        "source_shared": len(shared),
        "source_primary_only": len(left.keys() - right.keys()),
        "source_sensitivity_only": len(right.keys() - left.keys()),
        "tested_both": len(common),
        "primary_tested_only": len(first - second),
        "sensitivity_tested_only": len(second - first),
        "neither_tested": len((left.keys() | right.keys()) - first - second),
    }
    result: Record = {"eligibility": eligibility}
    for label, p_field, q_field, complete in (
        ("native_received", "native_p", "native_q", True),
        (
            "rust_recurrence",
            "rust_p",
            "rust_q",
            _collection_complete(primary) and _collection_complete(sensitivity),
        ),
    ):
        result[label] = _compare(
            [cast(float | None, getattr(left[key], p_field)) for key in common],
            [cast(float | None, getattr(right[key], p_field)) for key in common],
            [cast(float | None, getattr(left[key], q_field)) for key in common],
            [cast(float | None, getattr(right[key], q_field)) for key in common],
            complete=complete,
        )
    return result


def _write_diagnostics(
    exchanges: dict[str, Path],
    output: Path,
    *,
    identity: Record,
    expected: Record,
) -> Record:
    _require(
        os.name == "posix"
        and _mapping(exchanges).keys() == _mapping(expected).keys() == set(FAMILIES)
    )
    source = _source_identity(identity)
    pins = {family: _expected(expected[family]) for family in FAMILIES}
    _require(
        sum(pin["bytes"] for family in pins.values() for pin in family["files"].values())
        <= MAX_TOTAL_BYTES
    )
    for folder in exchanges.values():
        _private_directory(folder)
    primary, sensitivity = (exchanges[family] for family in FAMILIES)
    _require(not primary.is_relative_to(sensitivity) and not sensitivity.is_relative_to(primary))
    common = Path(os.path.commonpath([primary, sensitivity]))
    _private_directory(common)
    _require(output.is_absolute() and output.parent == common and not os.path.lexists(output))
    _private_directory(output.parent)
    families = {family: _receive(exchanges[family], family, pins[family]) for family in FAMILIES}
    for key in (
        "platform",
        "build",
        "annotation_release",
        "reactome_sha256",
        "generator_sha256",
        "runtime_R",
        "runtime_platform",
    ):
        _require(families["primary"].metadata[key] == families["sensitivity"].metadata[key])
    record: Record = {
        "schema": "kabuki-enrichment-diagnostics-v1",
        "identity": source,
        "sources": pins,
        "comparison": {
            "ranking": "spearman",
            "tie_rule": "average_exact",
            "bh_threshold": 0.05,
            "bh_inclusive": True,
        },
        "families": {
            name: {collection: _within(rows) for collection, rows in family.collections.items()}
            for name, family in families.items()
        },
        "primary_vs_sensitivity": {
            name: _between(
                families["primary"].collections[name], families["sensitivity"].collections[name]
            )
            for name in COLLECTIONS
        },
        **dict.fromkeys(DECISIONS, False),
    }
    encoded = (json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
    _require(len(encoded) <= MAX_OUTPUT_BYTES)
    # Recheck every consumed byte before creating the new private evidence file.
    for family, folder in exchanges.items():
        _private_directory(folder)
        for name in FILES:
            _read(folder / name, pins[family]["files"][name])
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return record


def write_diagnostics(
    exchanges: dict[str, Path],
    output: Path,
    *,
    identity: Record,
    expected: Record,
) -> Record:
    """Write one new private aggregate result from exact same-job exchange pins."""
    try:
        return _write_diagnostics(exchanges, output, identity=identity, expected=expected)
    except (OSError, UnicodeError, OverflowError, RecursionError, json.JSONDecodeError):
        raise ValueError("cannot receive private enrichment diagnostics") from None
