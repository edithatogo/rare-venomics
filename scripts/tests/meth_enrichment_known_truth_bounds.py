#!/usr/bin/env python3
"""Bound the fixed EN07 native and actual Rust requests without changing its inference."""

# SPDX-FileCopyrightText: Rare Venomics contributors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import hashlib
import json
import math
import re
import signal
import struct
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path
from types import FrameType
from typing import Any, NoReturn, TypeAlias

from meth_enrichment_known_truth_batches import (
    COMMON_FILES,
    DYNAMIC_HEADERS,
    HOLDS,
    MAX_FILE_BYTES,
    MAX_OUTPUT_BYTES,
    PLAN_HEADER,
    SETS,
    STATUSES,
    digest,
    expected_identity,
    frozen_plan,
    json_object,
    key_values,
    read_bounded,
    require,
    tsv,
)
from test_meth_enrichment_contract import (
    DECISION_THRESHOLD,
    INTERVAL_DIGITS,
    INTERVAL_WIDTH_LIMIT,
    MAX_DRAWS,
    MAX_FAMILY_STATES,
    MAX_STATES,
    NATIVE_TOLERANCE,
    Interval,
    bh_bound,
    directed_context,
    interval_comparison,
    interval_decision,
    interval_tail,
    interval_work,
)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "meth-enrichment-known-truth-bounds-v1"
SIDECAR = "rust-known-truth-native-request.tsv"
SUMMARY_BYTES = 32 * 1024
COMPARISON_BYTES = 64 * 1024 * 1024
INPUT_FILE_BYTES = 64 * 1024 * 1024
PLANNED_CASES = 3072
PLANNED_OUTCOMES = 33792
SOURCE_FILES = (
    "scripts/tests/meth_enrichment_known_truth_bounds.py",
    "scripts/tests/test_meth_enrichment_known_truth_bounds.py",
    "scripts/tests/test_meth_enrichment_contract.py",
    "scripts/tests/meth_enrichment_known_truth.R",
    "scripts/tests/meth_enrichment_known_truth_batches.py",
    "tools/sesame-rs/crates/meth-enrichment/examples/qualify_enrichment.rs",
    "tools/sesame-rs/crates/meth-enrichment/examples/qualify_enrichment/known_truth.rs",
    "tools/sesame-rs/crates/meth-enrichment/src/statistics.rs",
    "tools/sesame-rs/crates/meth-enrichment/src/mapping.rs",
    "tools/sesame-rs/crates/meth-enrichment/src/lib.rs",
    "tools/sesame-rs/Cargo.toml",
    "tools/sesame-rs/Cargo.lock",
    ".github/workflows/performance-rust-qualification.yml",
    "research/qualification/t07-supported-domain-2026-12-28/protocol.md",
    "research/qualification/t07-supported-domain-2026-12-28/consumer-decision.md",
)
SIDE_COLUMNS = (
    "case_id",
    "set_id",
    "native_red",
    "native_white",
    "native_draws",
    "native_fractional_de",
    "native_reported_de",
    "native_odds",
    "native_odds_bits",
    "rust_red",
    "rust_white",
    "rust_draws",
    "rust_fractional_de",
    "rust_reported_de",
    "rust_odds",
    "rust_odds_bits",
    "native_raw_p",
    "native_raw_fdr",
    "rust_request_p",
    "rust_request_fdr",
    "native_request_p",
    "native_request_fdr",
    "receiver_status",
    "rust_request_status",
    "rust_request_fdr_status",
    "native_request_status",
    "native_request_fdr_status",
)
RUST_COLUMNS = (
    "case_id",
    "set_id",
    "native_receiver_fdr",
    "diagnostic_p",
    "diagnostic_fdr",
    "receiver_status",
    "diagnostic_status",
)
EXTRA_COLUMNS = (
    "original_native_status",
    "original_native_raw_p",
    "original_native_raw_fdr",
    "native_p_lower",
    "native_p_upper",
    "native_q_lower",
    "native_q_upper",
    "rust_p_lower",
    "rust_p_upper",
    "rust_q_lower",
    "rust_q_upper",
    "native_p_matches",
    "native_q_matches",
    "native_decision_matches",
    "native_request_p_matches",
    "native_request_q_matches",
    "native_request_decision_matches",
    "rust_request_p_matches",
    "rust_request_q_matches",
    "rust_request_decision_matches",
    "rust_on_native_p_matches",
    "rust_on_native_q_matches",
    "rust_on_native_decision_matches",
    "legacy_p_mismatch",
    "legacy_fdr_mismatch",
    "legacy_decision_mismatch",
    "classification",
    "reason",
)
CLASSES = (
    "concordant",
    "candidate_error",
    "native_approximation",
    "parameter_rounding",
    "both",
    "both_within_tolerance_nontransitive_difference",
    "unavailable",
    "unresolved",
)
RequestKey: TypeAlias = tuple[int, int, int, int, str, str]
Tables: TypeAlias = dict[str, bytes]
Comparison: TypeAlias = tuple[bool | None, bool | None, bool | None]
SURFACES = ("native", "native_request", "rust_request", "rust_on_native")


def bits(value: float) -> str:
    return struct.pack(">d", value).hex()


def finite(token: str) -> float:
    require(bool(token) and token == token.strip(), "noncanonical numeric token")
    value = float(token)
    require(math.isfinite(value), "nonfinite observation")
    return value


def unsigned(token: str) -> int:
    require(re.fullmatch(r"0|[1-9][0-9]*", token) is not None, "invalid unsigned count")
    value = int(token)
    require(value <= 2_000_000_000, "count exceeds finite-urn domain")
    return value


def optional(token: str) -> float | None:
    return None if token == "NA" else finite(token)


def same_float(first: str, second: str) -> bool:
    if first == "NA" or second == "NA":
        return first == second
    return bits(finite(first)) == bits(finite(second))


def near(first: float, second: float) -> bool:
    # Match the existing Rust diagnostic counter, including its binary64 arithmetic.
    tolerance = float(NATIVE_TOLERANCE)
    error = abs(first - second)
    return error <= tolerance or error <= tolerance * max(abs(first), abs(second))


def checked_probability(token: str, *, raw_zero: bool = False) -> float:
    value = finite(token)
    require(value >= 0, "negative probability")
    require(value <= 1 or (raw_zero and near(value, 1.0)), "probability exceeds one")
    return value


@dataclass(frozen=True)
class Request:
    red: int
    white: int
    draws: int
    fractional: float
    reported: int
    odds: float

    @property
    def key(self) -> RequestKey:
        return (
            self.red,
            self.white,
            self.draws,
            self.reported,
            bits(self.fractional),
            bits(self.odds),
        )

    @property
    def arguments(self) -> tuple[int, int, int, int, float]:
        return self.red, self.white, self.draws, self.reported, self.odds


@dataclass(frozen=True)
class Observation:
    case_id: str
    set_id: str
    native: Request | None
    rust: Request | None
    native_p: float | None
    native_q: float | None
    rust_p: float | None
    rust_q: float | None
    native_request_p: float | None
    native_request_q: float | None
    status: str
    sidecar: tuple[str, ...]
    original_p: str
    original_q: str


def ordered_rows(
    raw: bytes, columns: tuple[str, ...], keys: list[tuple[str, ...]]
) -> list[dict[str, str]]:
    rows = [values for values, _ in tsv(raw, columns)]
    require(len(rows) == len(keys), "missing or extra planned rows")
    width = len(keys[0]) if keys else 0
    require([tuple(row[:width]) for row in rows] == keys, "duplicate or reordered planned rows")
    return [dict(zip(columns, row, strict=True)) for row in rows]


def checked_request(row: dict[str, str], prefix: str) -> Request | None:
    fields = ("red", "white", "draws", "fractional_de", "reported_de", "odds", "odds_bits")
    values = [row[prefix + "_" + field] for field in fields]
    if "NA" in values:
        require(all(value == "NA" for value in values), "partially unavailable request")
        return None
    red, white, draws = (unsigned(value) for value in values[:3])
    fractional, reported, odds = finite(values[3]), unsigned(values[4]), finite(values[5])
    require(0 <= fractional <= red and math.floor(fractional) == reported, "changed floor DE")
    require(red + white == 128 and draws <= 128, "changed fixed EN07 population")
    require(re.fullmatch(r"[0-9a-f]{16}", values[6]) is not None, "invalid odds bits")
    require(values[6] == bits(odds), "request odds bits disagree with exported value")
    interval_work(red, white, draws, reported, odds)
    return Request(red, white, draws, fractional, reported, odds)


def checked_status(value: str, *, fdr: bool = False) -> None:
    allowed = (
        {"computed", "error:incomplete_family"}
        if fdr
        else {
            "computed",
            "not_computed",
            "native_unavailable",
        }
    )
    require(
        value in allowed or (value.startswith("error:") and 6 < len(value) <= 512),
        "invalid candidate result status",
    )


def receive_tables(files: Tables, plan: list[tuple[str, ...]]) -> list[Observation]:
    cases = [row[0] for row in plan]
    require(len(cases) == len(set(cases)), "duplicate frozen case identity")
    require(
        [tuple(row) for row, _ in tsv(files["planned.tsv"], PLAN_HEADER)] == plan,
        "native plan differs from frozen plan",
    )
    native_keys = [(case, term) for case in cases for term in SETS]
    sorted_keys = [(case, term) for case in sorted(cases) for term in SETS]
    ordered_rows(files["planned-results.tsv"], ("case_id", "set_id"), native_keys)
    states = ordered_rows(
        files["case-status.tsv"], DYNAMIC_HEADERS["case-status.tsv"], [(case,) for case in cases]
    )
    by_case = {row["case_id"]: row["status"] for row in states}
    require(all(value in STATUSES for value in by_case.values()), "unknown native case status")
    native = ordered_rows(
        files["native-results.tsv"], DYNAMIC_HEADERS["native-results.tsv"], native_keys
    )
    original = ordered_rows(files["rust-known-truth-results.tsv"], RUST_COLUMNS, sorted_keys)
    sidecar = ordered_rows(files[SIDECAR], SIDE_COLUMNS, sorted_keys)
    originals = {(row["case_id"], row["set_id"]): row for row in original}
    sides = {(row["case_id"], row["set_id"]): row for row in sidecar}
    observations: list[Observation] = []
    for raw in native:
        key = raw["case_id"], raw["set_id"]
        side, old = sides[key], originals[key]
        status = raw["status"]
        require(status == by_case[key[0]], "native set/case status mismatch")
        red = unsigned(raw["N"])
        require(red == (64 if key[1] in ("high", "low") else 16), "changed frozen set size")
        native_request = checked_request(side, "native")
        rust_request = checked_request(side, "rust")
        require(side["receiver_status"] == old["receiver_status"], "changed receiver status")
        receiver = side["receiver_status"]
        require(
            receiver in ("concordant", "native_unavailable")
            or (receiver.startswith("error:") and 6 < len(receiver) <= 512),
            "invalid receiver status",
        )
        for field in ("rust_request_status", "native_request_status"):
            checked_status(side[field])
        for field in ("rust_request_fdr_status", "native_request_fdr_status"):
            checked_status(side[field], fdr=True)
        for side_name, old_name in (
            ("rust_request_p", "diagnostic_p"),
            ("rust_request_fdr", "diagnostic_fdr"),
        ):
            require(same_float(side[side_name], old[old_name]), "changed original Rust result bits")
        p_status = side["rust_request_status"]
        expected_status = (
            "computed_p_incomplete_family"
            if p_status == "computed" and side["rust_request_fdr"] == "NA"
            else p_status
        )
        require(old["diagnostic_status"] == expected_status, "changed original diagnostic status")
        native_p = native_q = None
        if status == "computed":
            expected = Request(
                red,
                128 - red,
                unsigned(raw["draws"]),
                finite(raw["fractional_DE"]),
                unsigned(raw["DE"]),
                finite(raw["odds"]),
            )
            require(native_request is not None, "computed native request unavailable")
            assert native_request is not None
            require(native_request.key == expected.key, "changed exact native request")
            native_p = checked_probability(raw["raw_p"], raw_zero=expected.reported == 0)
            native_q = checked_probability(raw["raw_fdr"])
            require(same_float(side["native_raw_p"], raw["raw_p"]), "changed native p bits")
            require(same_float(side["native_raw_fdr"], raw["raw_fdr"]), "changed native FDR bits")
        else:
            require(native_request is None, "unavailable native request presented as computed")
            require(
                side["native_raw_p"] == side["native_raw_fdr"] == "NA",
                "unavailable native probability presented as computed",
            )
            for field in ("fractional_DE", "DE", "draws", "odds", "raw_p", "raw_fdr"):
                optional(raw[field])
        values: list[float | None] = []
        for value_field, status_field in (
            ("rust_request_p", "rust_request_status"),
            ("rust_request_fdr", "rust_request_fdr_status"),
            ("native_request_p", "native_request_status"),
            ("native_request_fdr", "native_request_fdr_status"),
        ):
            value = optional(side[value_field])
            require(
                (value is not None) == (side[status_field] == "computed"), "result/status mismatch"
            )
            if value is not None:
                checked_probability(side[value_field])
            values.append(value)
        if receiver == "concordant":
            require(status == "computed" and rust_request is not None, "unbound Rust request")
            require(native_request is not None, "concordant receiver has no native request")
            assert native_request is not None and rust_request is not None
            require(
                (rust_request.red, rust_request.white, rust_request.draws, rust_request.reported)
                == (
                    native_request.red,
                    native_request.white,
                    native_request.draws,
                    native_request.reported,
                )
                and near(rust_request.fractional, native_request.fractional)
                and near(rust_request.odds, native_request.odds),
                "derived request violates original receiving tolerance",
            )
            received_q = checked_probability(old["native_receiver_fdr"])
            require(
                native_q is not None and near(received_q, native_q), "native receiver FDR drift"
            )
            require(
                native_q is not None and (received_q <= 0.05) == (native_q <= 0.05),
                "native receiver decision drift",
            )
        else:
            require(
                rust_request is None and all(value is None for value in values), "false completion"
            )
            require(old["native_receiver_fdr"] == "NA", "failed receiver has adjusted output")
        observations.append(
            Observation(
                *key,
                native_request,
                rust_request,
                native_p,
                native_q,
                values[0],
                values[1],
                values[2],
                values[3],
                status,
                tuple(side[column] for column in SIDE_COLUMNS),
                raw["raw_p"],
                raw["raw_fdr"],
            )
        )
    return observations


def identities(files: Tables) -> dict[str, dict[str, int | str]]:
    return {
        name: {"bytes": len(value), "sha256": digest(value)}
        for name, value in sorted(files.items())
    }


def snapshot(directory: Path) -> Tables:
    require(directory.is_dir() and not directory.is_symlink(), "invalid exchange directory")
    entries = list(directory.iterdir())
    require(len(entries) <= 64, "exchange file count exceeds bound")
    require(
        all(path.is_file() and not path.is_symlink() for path in entries)
        and sum(path.stat().st_size for path in entries) <= MAX_OUTPUT_BYTES,
        "exchange entries or aggregate size exceed bounds",
    )
    files = {path.name: read_bounded(path, INPUT_FILE_BYTES) for path in entries}
    require(sum(map(len, files.values())) <= MAX_OUTPUT_BYTES, "exchange exceeds total byte cap")
    return files


def validate_closure(files: Tables) -> dict[str, Any]:
    expected = (
        set(COMMON_FILES)
        | set(DYNAMIC_HEADERS)
        | {
            "metadata.tsv",
            "known-truth-assembly.json",
        }
    )
    manifest: dict[str, str] = {}
    for line in files["sha256sums.txt"].decode("ascii").splitlines():
        require(
            len(line) > 66
            and line[64:66] == "  "
            and re.fullmatch(r"[0-9a-f]{64}", line[:64]) is not None,
            "invalid assembly manifest",
        )
        checksum, name = line[:64], line[66:]
        require(name in expected and name not in manifest, "unexpected manifest identity")
        manifest[name] = checksum
    require(set(manifest) == expected, "incomplete assembly manifest")
    require(
        all(digest(files[name]) == value for name, value in manifest.items()), "input hash mismatch"
    )
    assembly = json_object(files["known-truth-assembly.json"])
    identity = expected_identity()
    require(
        assembly.get("schema") == "meth-enrichment-known-truth-assembly-v1"
        and assembly.get("identity") == identity
        and assembly.get("planned_cases") == PLANNED_CASES
        and assembly.get("planned_set_results") == PLANNED_OUTCOMES
        and assembly.get("prior_attempts_included") is False
        and assembly.get("execution_records_complete") is True
        and assembly.get("partition_rule") == "replicate_minus_one_modulo_8"
        and all(assembly.get(key) is False for key in HOLDS),
        "assembly is not the exact current-run fixed family",
    )
    metadata = key_values(files["metadata.tsv"], ("key", "value"))
    for key, value in {
        "schema": "meth-enrichment-known-truth-v1",
        "planned_cases": "3072",
        "planned_set_results": "33792",
        "execution_mode": "assembled_disjoint_batches",
        "assembly_input_cases": "3072",
        "assembly_input_set_results": "33792",
        "assembly_source_revision": identity["source_revision"],
        "assembly_run_id": identity["run_id"],
        "assembly_run_attempt": identity["run_attempt"],
    }.items():
        require(metadata.get(key) == value, "metadata/assembly source or denominator mismatch")
    for name in ("known-truth-summary.tsv", "rust-known-truth-receipt.tsv"):
        values = key_values(files[name], ("key", "value"))
        require(values.get("planned_cases") == "3072", "changed original receiving denominator")
        require(
            all(values.get(key, "false") == "false" for key in HOLDS),
            "original scientific or adoption hold changed",
        )
    return {
        "identity": identity,
        "native_primary_status": key_values(files["known-truth-summary.tsv"], ("key", "value")).get(
            "primary_status"
        ),
        "assembly_sha256": digest(files["known-truth-assembly.json"]),
        "original_native_manifest_sha256": digest(files["sha256sums.txt"]),
    }


def preflight(rows: list[Observation]) -> tuple[dict[RequestKey, Request], int]:
    requests: dict[RequestKey, Request] = {}
    for row in rows:
        for request in (row.native, row.rust):
            if request is not None:
                require(
                    math.isfinite(request.fractional)
                    and 0 <= request.fractional <= request.red
                    and math.floor(request.fractional) == request.reported,
                    "invalid complete request fractional count",
                )
                requests.setdefault(request.key, request)
    work = [interval_work(*request.arguments) for request in requests.values()]
    require(all(count <= MAX_STATES for count in work), "request exceeds interval work cap")
    total = sum(work)
    require(total <= MAX_FAMILY_STATES, "unique requests exceed aggregate interval work cap")
    return requests, total


def narrow(bounds: Interval) -> bool:
    lower, upper = bounds
    return (
        lower.is_finite()
        and upper.is_finite()
        and 0 <= lower <= upper <= 1
        and directed_context(ROUND_CEILING).subtract(upper, lower) <= INTERVAL_WIDTH_LIMIT
    )


def family_bounds(values: list[Interval]) -> list[Interval]:
    require(len(values) == len(SETS), "BH requires the complete eleven-set family")
    lower = bh_bound([value[0] for value in values], ROUND_FLOOR)
    upper = bh_bound([value[1] for value in values], ROUND_CEILING)
    return list(zip(lower, upper, strict=True))


def interval_verdict(observed: float, bounds: Interval) -> tuple[bool | None, Decimal]:
    """Certify agreement or disagreement over the whole outward enclosure."""
    passed, maximum_error = interval_comparison(observed, bounds)
    if passed:
        return True, maximum_error
    lower, upper = bounds
    point = Decimal.from_float(observed)
    down, up = directed_context(ROUND_FLOOR), directed_context(ROUND_CEILING)
    minimum_error = max(down.subtract(lower, point), down.subtract(point, upper), Decimal(0))
    maximum_allowance = max(
        NATIVE_TOLERANCE,
        up.multiply(NATIVE_TOLERANCE, max(point.copy_abs(), upper)),
    )
    if minimum_error > maximum_allowance:
        return False, maximum_error
    return None, maximum_error


def comparison_with_errors(
    probability: float, adjusted: float, p: Interval, q: Interval
) -> tuple[Comparison, tuple[Decimal, Decimal]]:
    p_match, p_error = interval_verdict(probability, p)
    q_match, q_error = interval_verdict(adjusted, q)
    decision = interval_decision(q)
    return (
        p_match,
        q_match,
        None if decision is None else (adjusted <= 0.05) == decision,
    ), (p_error, q_error)


def comparison(probability: float, adjusted: float, p: Interval, q: Interval) -> Comparison:
    return comparison_with_errors(probability, adjusted, p, q)[0]


def classification(
    native: Comparison,
    native_request: Comparison,
    rust_request: Comparison,
    cross: Comparison,
    legacy: tuple[bool, bool, bool],
) -> str:
    checks = (*native, *native_request, *rust_request, *cross)
    if any(value is None for value in checks):
        return "unresolved"
    if not all((*native_request, *rust_request)):
        return "candidate_error"
    native_error, parameter_error = not all(native), not all(cross)
    if native_error and parameter_error:
        return "both"
    if native_error:
        return "native_approximation"
    if parameter_error:
        return "parameter_rounding"
    if any(legacy):
        return "both_within_tolerance_nontransitive_difference"
    return "concordant"


def display(value: object) -> str:
    if value is None:
        return "NA"
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def legacy_differences(row: Observation) -> tuple[bool, bool, bool] | None:
    if row.native_p is None or row.native_q is None or row.rust_p is None or row.rust_q is None:
        return None
    return (
        not near(row.rust_p, row.native_p),
        not near(row.rust_q, row.native_q),
        (row.rust_q <= 0.05) != (row.native_q <= 0.05),
    )


def observation_counts(rows: list[Observation]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for row in rows:
        legacy = legacy_differences(row)
        if legacy is not None:
            counts["legacy_comparable_terms"] += 1
            counts["legacy_mismatch_terms"] += int(any(legacy))
            for name, value in zip(("p", "fdr", "decision"), legacy, strict=True):
                counts["legacy_" + name + "_mismatches"] += int(value)
        counts["total_request_observations"] += int(row.native is not None) + int(
            row.rust is not None
        )
        counts["native_raw_p_above_one"] += int(row.native_p is not None and row.native_p > 1)
        counts["parameter_bits_differ"] += int(
            row.native is not None and row.rust is not None and row.native.key != row.rust.key
        )
    for key in (
        "legacy_comparable_terms",
        "legacy_mismatch_terms",
        "native_raw_p_above_one",
        "total_request_observations",
    ):
        counts.setdefault(key, 0)
    for name in ("p", "fdr", "decision"):
        counts.setdefault("legacy_" + name + "_mismatches", 0)
    return counts


def unavailable_row(row: Observation, category: str, reason: str) -> tuple[str, ...]:
    extras = {column: "NA" for column in EXTRA_COLUMNS}
    extras.update(
        original_native_status=row.status,
        original_native_raw_p=row.original_p,
        original_native_raw_fdr=row.original_q,
        classification=category,
        reason=reason,
    )
    legacy = legacy_differences(row)
    if legacy is not None:
        for name, value in zip(("p", "fdr", "decision"), legacy, strict=True):
            extras["legacy_" + name + "_mismatch"] = display(value)
    return row.sidecar + tuple(extras[column] for column in EXTRA_COLUMNS)


def evaluate(rows: list[Observation]) -> tuple[list[tuple[str, ...]], dict[str, Any]]:
    requests, work = preflight(rows)
    cache: dict[RequestKey, Interval | None] = {}
    errors: Counter[str] = Counter()
    maximum_width = Decimal(0)
    maximum_errors: dict[str, Decimal] = {}
    for key, request in requests.items():
        try:
            bounds = interval_tail(*request.arguments)
            if not narrow(bounds):
                raise ArithmeticError("interval exceeds frozen width or probability bounds")
            cache[key] = bounds
            maximum_width = max(
                maximum_width, directed_context(ROUND_CEILING).subtract(bounds[1], bounds[0])
            )
        except (ArithmeticError, ValueError) as error:
            cache[key] = None
            errors[type(error).__name__] += 1
    families: dict[str, list[Observation]] = {}
    for row in rows:
        families.setdefault(row.case_id, []).append(row)
    result: list[tuple[str, ...]] = []
    counts = observation_counts(rows)
    categories: Counter[str] = Counter()
    mismatch_categories: Counter[str] = Counter()
    for family in families.values():
        require(tuple(row.set_id for row in family) == SETS, "incomplete or reordered BH family")
        native_p_bounds: list[Interval] = []
        rust_p_bounds: list[Interval] = []
        available = True
        for row in family:
            complete = all(
                value is not None
                for value in (
                    row.native,
                    row.rust,
                    row.native_p,
                    row.native_q,
                    row.rust_p,
                    row.rust_q,
                    row.native_request_p,
                    row.native_request_q,
                )
            )
            if not complete:
                available = False
            if row.native is not None and cache.get(row.native.key) is not None:
                bound = cache[row.native.key]
                assert bound is not None
                native_p_bounds.append(bound)
            if row.rust is not None and cache.get(row.rust.key) is not None:
                bound = cache[row.rust.key]
                assert bound is not None
                rust_p_bounds.append(bound)
        bounded = len(native_p_bounds) == len(rust_p_bounds) == len(SETS)
        if not available or not bounded:
            category = "unavailable" if not available else "unresolved"
            for row in family:
                result.append(unavailable_row(row, category, "incomplete_full_family"))
                categories[category] += 1
                legacy = legacy_differences(row)
                if legacy is not None and any(legacy):
                    mismatch_categories[category] += 1
            continue
        native_q_bounds = family_bounds(native_p_bounds)
        rust_q_bounds = family_bounds(rust_p_bounds)
        for lower, upper in (*native_q_bounds, *rust_q_bounds):
            maximum_width = max(
                maximum_width, directed_context(ROUND_CEILING).subtract(upper, lower)
            )
        if not all(narrow(value) for value in (*native_q_bounds, *rust_q_bounds)):
            for row in family:
                result.append(unavailable_row(row, "unresolved", "adjusted_interval_outside_bound"))
                categories["unresolved"] += 1
                legacy = legacy_differences(row)
                if legacy is not None and any(legacy):
                    mismatch_categories["unresolved"] += 1
            continue
        counts["compared_cases"] += 1
        for index, row in enumerate(family):
            assert row.native_p is not None and row.native_q is not None
            assert row.rust_p is not None and row.rust_q is not None
            assert row.native_request_p is not None and row.native_request_q is not None
            np, nq = native_p_bounds[index], native_q_bounds[index]
            rp, rq = rust_p_bounds[index], rust_q_bounds[index]
            native_match, native_errors = comparison_with_errors(row.native_p, row.native_q, np, nq)
            native_request_match, native_request_errors = comparison_with_errors(
                row.native_request_p, row.native_request_q, np, nq
            )
            rust_match, rust_errors = comparison_with_errors(row.rust_p, row.rust_q, rp, rq)
            cross_match, cross_errors = comparison_with_errors(row.rust_p, row.rust_q, np, nq)
            for label, error_values in zip(
                SURFACES,
                (native_errors, native_request_errors, rust_errors, cross_errors),
                strict=True,
            ):
                for field, error_bound in zip(("p", "fdr"), error_values, strict=True):
                    name = label + "_" + field
                    maximum_errors[name] = max(maximum_errors.get(name, Decimal(0)), error_bound)
            legacy = legacy_differences(row)
            assert legacy is not None
            category = classification(
                native_match, native_request_match, rust_match, cross_match, legacy
            )
            categories[category] += 1
            if any(legacy):
                mismatch_categories[category] += 1
            for label, values in (
                ("native", native_match),
                ("native_request", native_request_match),
                ("rust_request", rust_match),
                ("rust_on_native", cross_match),
            ):
                for field, matched in zip(("p", "q", "decision"), values, strict=True):
                    counts[label + "_" + field + "_mismatches"] += int(matched is False)
                    counts[label + "_" + field + "_unresolved"] += int(matched is None)
            counts["compared_set_outcomes"] += 1
            extras = [
                row.status,
                row.original_p,
                row.original_q,
                *np,
                *nq,
                *rp,
                *rq,
                *native_match,
                *native_request_match,
                *rust_match,
                *cross_match,
                *legacy,
                category,
                "resolved" if category != "unresolved" else "interval_comparison_ambiguous",
            ]
            require(len(extras) == len(EXTRA_COLUMNS), "comparison export shape changed")
            result.append(row.sidecar + tuple(display(value) for value in extras))
    for key in ("compared_cases", "compared_set_outcomes", "legacy_mismatch_terms"):
        counts.setdefault(key, 0)
    for name in ("p", "fdr", "decision"):
        counts.setdefault("legacy_" + name + "_mismatches", 0)
    passed = (
        bool(rows)
        and counts["compared_set_outcomes"] == len(rows)
        and not any(
            categories[category] for category in ("candidate_error", "unavailable", "unresolved")
        )
        and not errors
    )
    return result, {
        "fixture_mathematical_comparison_passed": passed,
        "status": "complete" if passed else "comparison_failed",
        **dict(counts),
        "classifications": {category: categories[category] for category in CLASSES},
        "legacy_mismatch_classifications": {
            category: mismatch_categories[category] for category in CLASSES
        },
        "unique_complete_requests": len(requests),
        "memoized_request_reuses": counts["total_request_observations"] - len(requests),
        "unique_request_state_updates": work,
        "maximum_interval_width": str(maximum_width),
        "maximum_interval_width_scope": "all_evaluated_native_and_rust_p_and_complete_family_BH",
        "maximum_outward_absolute_errors": {
            label: {
                field: (
                    str(maximum_errors[label + "_" + field])
                    if label + "_" + field in maximum_errors
                    else None
                )
                for field in ("p", "fdr")
            }
            for label in SURFACES
        },
        "interval_errors": dict(errors),
    }


def base_summary() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "status": "error",
        "fixture_mathematical_comparison_passed": False,
        "planned_cases": PLANNED_CASES,
        "planned_set_outcomes": PLANNED_OUTCOMES,
        "compared_cases": 0,
        "compared_set_outcomes": 0,
        "interval_digits": INTERVAL_DIGITS,
        "interval_width_limit": str(INTERVAL_WIDTH_LIMIT),
        "maximum_draws": MAX_DRAWS,
        "maximum_request_state_updates": MAX_STATES,
        "maximum_unique_request_state_updates": MAX_FAMILY_STATES,
        "native_tolerance": str(NATIVE_TOLERANCE),
        "decision_threshold_binary64": str(DECISION_THRESHOLD),
        "comparison": "original_absolute_OR_relative_tolerance",
        "comparison_certification": "whole_enclosure_agreement_disagreement_or_unresolved",
        "scope": "fixed_EN07_request_attribution_no_new_scientific_inference",
        **dict.fromkeys(HOLDS, False),
        "method_acceptance": False,
        "replacement_qualification": False,
        "publication": False,
        "sources": {},
        "inputs": {},
    }


def failed_rows(plan: list[tuple[str, ...]], reason: str) -> Iterable[tuple[str, ...]]:
    for case in plan:
        for term in SETS:
            row = {column: "NA" for column in (*SIDE_COLUMNS, *EXTRA_COLUMNS)}
            row.update(case_id=case[0], set_id=term, classification="unresolved", reason=reason)
            yield tuple(row[column] for column in (*SIDE_COLUMNS, *EXTRA_COLUMNS))


def write_comparisons(path: Path, rows: Iterable[tuple[str, ...]]) -> dict[str, int | str]:
    checksum = hashlib.sha256()
    size = 0
    count = 0
    with path.open("xb") as stream:
        header = ("\t".join((*SIDE_COLUMNS, *EXTRA_COLUMNS)) + "\n").encode()
        require(len(header) <= COMPARISON_BYTES, "comparison header exceeds byte cap")
        stream.write(header)
        checksum.update(header)
        size += len(header)
        for row in rows:
            require(len(row) == len(SIDE_COLUMNS) + len(EXTRA_COLUMNS), "wrong output row width")
            require(
                all(not any(c in value for c in "\t\r\n") for value in row), "invalid output token"
            )
            raw = ("\t".join(row) + "\n").encode()
            require(size + len(raw) <= COMPARISON_BYTES, "comparison output exceeds byte cap")
            stream.write(raw)
            checksum.update(raw)
            size += len(raw)
            count += 1
    return {"bytes": size, "sha256": checksum.hexdigest(), "rows": count}


def interrupted(signum: int, _frame: FrameType | None) -> NoReturn:
    raise TimeoutError(f"bounded numerical evaluation interrupted by signal {signum}")


def main(arguments: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if arguments is None else arguments
    if len(arguments) != 2:
        raise ValueError("usage: meth_enrichment_known_truth_bounds.py EXCHANGE_DIR OUTPUT_DIR")
    original_exchange, original_output = (Path(value) for value in arguments)
    require(not original_exchange.is_symlink() and not original_output.is_symlink(), "symlink root")
    exchange, output = original_exchange.resolve(), original_output.resolve()
    require(
        not output.is_relative_to(exchange) and not exchange.is_relative_to(output),
        "output must be strictly outside the exchange",
    )
    output.mkdir(parents=True, exist_ok=False)
    summary = base_summary()
    plan = frozen_plan()
    files: Tables = {}
    report_rows: Iterable[tuple[str, ...]] = failed_rows(plan, "input_or_preflight_error")
    previous_handler = signal.signal(signal.SIGTERM, interrupted)
    try:
        require(
            len(plan) == PLANNED_CASES and len(plan) * len(SETS) == PLANNED_OUTCOMES, "changed plan"
        )
        source_bytes = {name: read_bounded(ROOT / name, MAX_FILE_BYTES) for name in SOURCE_FILES}
        summary["sources"] = identities(source_bytes)
        files = snapshot(exchange)
        summary["inputs"] = identities(files)
        summary["closure"] = validate_closure(files)
        summary["identity"] = summary["closure"]["identity"]
        for key in ("source_revision", "event_head_sha", "run_id", "run_attempt"):
            summary[key] = summary["identity"][key]
        rows = receive_tables(files, plan)
        summary.update(observation_counts(rows))
        computed = sum(row.status == "computed" for row in rows)
        metadata = key_values(files["metadata.tsv"], ("key", "value"))
        require(
            computed == unsigned(metadata["native_computed"]) * len(SETS),
            "computed census mismatch",
        )
        report_rows, result = evaluate(rows)
        summary.update(result)
        require(
            snapshot(exchange) == files
            and all(
                read_bounded(ROOT / name, MAX_FILE_BYTES) == raw
                for name, raw in source_bytes.items()
            ),
            "input or source changed during qualification",
        )
        summary["inputs_reverified_after_evaluation"] = True
    except (ArithmeticError, KeyError, OSError, UnicodeError, ValueError) as error:
        summary.update(
            status="error",
            fixture_mathematical_comparison_passed=False,
            error_type=type(error).__name__,
            error=str(error)[:1024],
        )
    finally:
        signal.signal(signal.SIGTERM, previous_handler)
    try:
        summary["comparison_file"] = write_comparisons(output / "comparisons.tsv", report_rows)
        require(
            summary["comparison_file"]["rows"] == PLANNED_OUTCOMES, "output denominator incomplete"
        )
    except (OSError, ValueError) as error:
        summary.update(
            status="error",
            fixture_mathematical_comparison_passed=False,
            output_error_type=type(error).__name__,
            output_error=str(error)[:1024],
        )
        partial = output / "comparisons.tsv"
        if partial.is_file():
            with partial.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            summary["comparison_file"] = {
                "bytes": partial.stat().st_size,
                "sha256": checksum,
                "complete": False,
            }
    raw = (json.dumps(summary, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
    require(len(raw) <= SUMMARY_BYTES, "summary exceeds bounded log contract")
    temporary_summary = output / "summary.json.tmp"
    with temporary_summary.open("xb") as stream:
        stream.write(raw)
    temporary_summary.replace(output / "summary.json")
    print(raw.decode(), end="")
    return 0 if summary["fixture_mathematical_comparison_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
