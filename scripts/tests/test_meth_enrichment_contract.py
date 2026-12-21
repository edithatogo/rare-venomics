"""Independent, diagnostic-only finite-urn test oracle; no production imports.

Normal execution runs unittest. Explicit hosted diagnostics:
    python scripts/tests/test_meth_enrichment_contract.py \
        --native-diagnostic EXCHANGE_DIR REPORT_PATH
    python scripts/tests/test_meth_enrichment_contract.py \
        --native-family-bounds EXCHANGE_DIR REPORT_PATH
"""

# SPDX-FileCopyrightText: Rare Venomics contributors
# SPDX-License-Identifier: Apache-2.0

import csv
import hashlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from decimal import (
    ROUND_CEILING,
    ROUND_FLOOR,
    Clamped,
    Context,
    Decimal,
    DivisionByZero,
    Inexact,
    InvalidOperation,
    Overflow,
    Subnormal,
    Underflow,
    localcontext,
)
from fractions import Fraction
from itertools import permutations, product
from pathlib import Path
from typing import NamedTuple, TypeAlias
from unittest.mock import patch

Json: TypeAlias = None | bool | int | float | str | list["Json"] | dict[str, "Json"]
Rows: TypeAlias = dict[tuple[str, str], dict[str, str]]


class ExchangeSnapshot(NamedTuple):
    metadata: dict[str, str]
    population: int
    selected_genes: int
    parameters: Rows
    rust: Rows
    native: Rows
    inputs: dict[str, Json]
    sources: dict[str, Json]


PRECISIONS = (80, 120)
MAX_DRAWS = 1_000
MAX_STATES = 200_000
MAX_POPULATION = 2_000_000_000
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 50_000
STABILITY_TOLERANCE = Decimal("1e-60")
ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "scripts/tests/test_meth_enrichment_contract.py",
    "scripts/tests/meth_enrichment_reference.R",
    "tools/sesame-rs/crates/meth-enrichment/src/statistics.rs",
    "tools/sesame-rs/crates/meth-enrichment/src/lib.rs",
    "tools/sesame-rs/crates/meth-enrichment/examples/qualify_enrichment.rs",
    "tools/sesame-rs/Cargo.lock",
)
CASES = (
    ("GO", "GO:0050789", "largest residual in the first complete-family precision ladder"),
    ("Reactome", "R-HSA-1643685", "largest Reactome residual in that ladder"),
    ("GO", "GO:0019637", "opposite-sign residual with a fractional native threshold"),
    ("GO", "GO:0005929", "native direct-versus-sum discrepancy with a fractional threshold"),
    ("GO", "GO:0042826", "small native table control with a fractional threshold"),
)
COLUMNS = {
    "metadata.tsv": ("key", "value"),
    "set-intermediates.tsv": (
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
    ),
    "rust-tail-diagnostics.tsv": (
        "collection",
        "set_id",
        "native_raw_p",
        "native_received_p",
        "recurrence_p",
        "precise_native_p",
        "native_fallback",
        "recurrence_status",
    ),
    "native-tail-convergence.tsv": (
        "collection",
        "set_id",
        "default_direct",
        "default_status",
        "precise_sum",
        "precise_sum_status",
        "tighter_direct",
        "tighter_status",
        "finest_direct",
        "finest_status",
    ),
}


def backward_tail(
    red: int,
    white: int,
    draws: int,
    threshold: int,
    odds: float,
    *,
    digits: int = 80,
    max_states: int = MAX_STATES,
) -> Decimal:
    """P(final red count >= threshold), from backward conditional expectation.

    Terminal indicators are propagated towards the initial state. Each update
    divides the weighted sum of the two conditional outcomes by the remaining
    total weight. There is no forward probability distribution, tail summation,
    probability cutoff, complement reconstruction or renormalization.
    """
    if any(type(value) is not int for value in (red, white, draws, threshold, digits, max_states)):
        raise ValueError("counts, precision and work limit must be integers")
    if min(red, white, draws, threshold) < 0 or red + white > MAX_POPULATION:
        raise ValueError("invalid finite-urn population or count")
    if draws > red + white or draws > MAX_DRAWS or threshold > red:
        raise ValueError("invalid draw count or threshold")
    if not math.isfinite(odds) or odds <= 0:
        raise ValueError("odds must be finite and positive")
    if digits not in PRECISIONS or not 0 < max_states <= MAX_STATES:
        raise ValueError("unsupported precision or work limit")
    states = sum(min(t, red) - max(0, t - white) + 1 for t in range(draws))
    if states > max_states:
        raise ValueError("backward recurrence work limit exceeded")

    with localcontext(Context(prec=digits)):
        weight = Decimal.from_float(odds)
        following = [Decimal(int(k >= threshold)) for k in range(min(draws, red) + 1)]
        for drawn in range(draws - 1, -1, -1):
            current = [Decimal(0)] * (min(drawn, red) + 1)
            for selected in range(max(0, drawn - white), len(current)):
                red_weight = weight * (red - selected)
                white_weight = Decimal(white - drawn + selected)
                numerator = white_weight * following[selected]
                if selected < red:
                    numerator += red_weight * following[selected + 1]
                value = numerator / (red_weight + white_weight)
                if not value.is_finite() or not 0 <= value <= 1:
                    raise ArithmeticError("backward conditional probability outside [0, 1]")
                current[selected] = value
            following = current
        return following[0]


def read_bytes(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"input exceeds byte limit: {path.name}")
    return data


def read_tsv(data: bytes, columns: tuple[str, ...]) -> list[dict[str, str]]:
    text = data.decode("utf-8")
    if "\x00" in text:
        raise ValueError("NUL in TSV")
    reader = csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE, strict=True)
    if tuple(next(reader, [])) != columns:
        raise ValueError("unexpected TSV columns")
    result: list[dict[str, str]] = []
    for count, values in enumerate(reader, start=1):
        if count > MAX_ROWS or len(values) != len(columns):
            raise ValueError("excess rows or ragged TSV")
        if any(len(value) > 4096 for value in values):
            raise ValueError("oversized TSV field")
        result.append(dict(zip(columns, values, strict=True)))
    return result


def index_rows(rows: list[dict[str, str]]) -> Rows:
    indexed: Rows = {}
    for row in rows:
        key = (row["collection"], row["set_id"])
        if key[0] not in ("GO", "Reactome") or not key[1] or key in indexed:
            raise ValueError("invalid or duplicate family identifier")
        indexed[key] = row
    return indexed


def integer(token: str) -> int:
    if not token.isascii() or not token.isdecimal() or len(token) > 10:
        raise ValueError("invalid nonnegative integer token")
    value = int(token)
    if value > MAX_POPULATION:
        raise ValueError("integer exceeds population bound")
    return value


def finite(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite numeric observation")
    return value


def file_identity(data: bytes) -> dict[str, Json]:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def case_report(
    parameter: dict[str, str],
    rust: dict[str, str],
    native: dict[str, str],
    population: int,
    selected_genes: int,
    reason: str,
) -> dict[str, Json]:
    red = integer(parameter["N"])
    draws = integer(parameter["draws"])
    threshold = integer(parameter["native_integer_DE"])
    fractional = finite(parameter["fractional_DE"])
    odds = finite(parameter["odds"])
    if red > population or draws != selected_genes or not 0 <= fractional <= red:
        raise ValueError("inconsistent exported finite-urn request")
    if math.floor(fractional) != threshold:
        raise ValueError("exported integer DE does not match native floor coercion")
    if rust["recurrence_status"] != "computed":
        raise ValueError("selected Rust observation is unavailable")
    for field in ("default_status", "precise_sum_status", "tighter_status", "finest_status"):
        if native[field] != "computed":
            raise ValueError(f"selected native observation is unavailable: {field}")
    if finite(parameter["received_p"]) != finite(rust["native_received_p"]):
        raise ValueError("native received observation differs across input files")

    low = backward_tail(red, population - red, draws, threshold, odds, digits=80)
    high = backward_tail(red, population - red, draws, threshold, odds, digits=120)
    observed = {
        "rust_forward": rust["recurrence_p"],
        "native_raw": rust["native_raw_p"],
        "native_received": rust["native_received_p"],
        "native_direct_1e_12": rust["precise_native_p"],
        "native_default_direct": native["default_direct"],
        "native_precise_sum": native["precise_sum"],
        "native_direct_1e_14": native["tighter_direct"],
        "native_direct_1e_16": native["finest_direct"],
    }
    comparisons: dict[str, Json] = {}
    with localcontext(Context(prec=120)):
        difference = abs(low - high)
        for name, token in observed.items():
            value = finite(token)
            exact = Decimal.from_float(value)
            comparisons[name] = {
                "exported_token": token,
                "binary64_hex": value.hex(),
                "binary64_exact_decimal": str(exact),
                "decimal_80_minus_observation": str(low - exact),
                "decimal_120_minus_observation": str(high - exact),
                "absolute_difference_80": str(abs(low - exact)),
                "absolute_difference_120": str(abs(high - exact)),
            }
    return {
        "collection": parameter["collection"],
        "set_id": parameter["set_id"],
        "selection_reason": reason,
        "red": red,
        "white": population - red,
        "draws": draws,
        "fractional_de_exported": parameter["fractional_DE"],
        "threshold": threshold,
        "threshold_semantics": "inclusive upper tail at exported native_integer_DE",
        "odds_exported": parameter["odds"],
        "odds_binary64_hex": odds.hex(),
        "odds_binary64_exact_decimal": str(Decimal.from_float(odds)),
        "decimal_80": str(low),
        "decimal_120": str(high),
        "precision_absolute_difference": str(difference),
        "stable_at_diagnostic_tolerance": difference <= STABILITY_TOLERANCE,
        "comparisons": comparisons,
    }


def receive_exchange(exchange: Path) -> ExchangeSnapshot:
    tables: dict[str, list[dict[str, str]]] = {}
    inputs: dict[str, Json] = {}
    for name, columns in COLUMNS.items():
        data = read_bytes(exchange / name)
        inputs[name] = file_identity(data)
        tables[name] = read_tsv(data, columns)
    inputs["sha256sums.txt"] = file_identity(read_bytes(exchange / "sha256sums.txt"))
    metadata: dict[str, str] = {}
    for row in tables["metadata.tsv"]:
        if not row["key"] or row["key"] in metadata:
            raise ValueError("empty or duplicate metadata key")
        metadata[row["key"]] = row["value"]
    if metadata.get("schema") != "meth-enrichment-exchange-v1":
        raise ValueError("unsupported native exchange schema")
    population = integer(metadata["genes"])
    selected_genes = integer(metadata["selected_genes"])

    parameters = index_rows(tables["set-intermediates.tsv"])
    rust = index_rows(tables["rust-tail-diagnostics.tsv"])
    native = index_rows(tables["native-tail-convergence.tsv"])
    dispositions = {row["disposition"] for row in parameters.values()}
    if not dispositions <= {"tested", "no_gene_in_tested_universe"}:
        raise ValueError("unknown native set disposition")
    tested = {key for key, row in parameters.items() if row["disposition"] == "tested"}
    if set(rust) != tested or set(native) != tested:
        raise ValueError("complete input families differ")

    sources: dict[str, Json] = {}
    generator_digest = ""
    for name in SOURCE_FILES:
        data = read_bytes(ROOT / name)
        sources[name] = file_identity(data)
        if name == "scripts/tests/meth_enrichment_reference.R":
            generator_digest = hashlib.sha256(data).hexdigest()
    if metadata.get("generator_sha256") != generator_digest:
        raise ValueError("native exchange generator differs from checked-out source")

    return ExchangeSnapshot(
        metadata, population, selected_genes, parameters, rust, native, inputs, sources
    )


def build_report(exchange: Path, *, snapshot: ExchangeSnapshot | None = None) -> dict[str, Json]:
    snapshot = receive_exchange(exchange) if snapshot is None else snapshot
    metadata, population, selected_genes = (
        snapshot.metadata,
        snapshot.population,
        snapshot.selected_genes,
    )
    parameters, rust, native = snapshot.parameters, snapshot.rust, snapshot.native
    inputs, sources = snapshot.inputs, snapshot.sources
    tested = {key for key, row in parameters.items() if row["disposition"] == "tested"}
    for collection, set_id, _ in CASES:
        if (collection, set_id) not in tested:
            raise ValueError(f"fixed diagnostic case is absent: {collection}/{set_id}")

    cases: list[Json] = []
    stable = True
    for collection, set_id, reason in CASES:
        key = (collection, set_id)
        result = case_report(
            parameters[key], rust[key], native[key], population, selected_genes, reason
        )
        stable = stable and result["stable_at_diagnostic_tolerance"] is True
        cases.append(result)
    family_counts: dict[str, Json] = {
        collection: sum(key[0] == collection for key in tested) for collection in ("GO", "Reactome")
    }
    native_metadata: dict[str, Json] = {key: value for key, value in metadata.items()}
    return {
        "schema": "meth-enrichment-decimal-diagnostic-v1",
        "diagnostic_only": True,
        "acceptance": False,
        "status": "complete" if stable else "precision_unstable",
        "algorithm": "backward weighted conditional expectation over every reachable state",
        "precisions": [80, 120],
        "stability_tolerance": str(STABILITY_TOLERANCE),
        "stability_is_certified_error_bound": False,
        "native_qualification_tolerance": "unchanged; owned by complete-family receiver",
        "selection": "five fixed exploratory cases; no replacement or full-family admission",
        "selection_origin_run": 50491064765,
        "selected_cases": len(cases),
        "input_tested_terms": len(tested),
        "input_family_counts": family_counts,
        "input_empty_sets": len(parameters) - len(tested),
        "maximum_states_per_evaluation": MAX_STATES,
        "maximum_draws": MAX_DRAWS,
        "source_revision_reported_by_github": os.environ.get("GITHUB_SHA"),
        "python_version": sys.version,
        "input_files": inputs,
        "source_files": sources,
        "native_metadata": native_metadata,
        "cases": cases,
    }


FAMILY_COLUMNS = ("collection", "set_id", "recurrence_fdr", "status")
MAX_FAMILY_STATES = 50_000_000
INTERVAL_DIGITS = 80
INTERVAL_WIDTH_LIMIT = Decimal("1e-60")
NATIVE_TOLERANCE = Decimal("1e-12")
DECISION_THRESHOLD = Decimal.from_float(0.05)
Interval: TypeAlias = tuple[Decimal, Decimal]


def directed_context(rounding: str) -> Context:
    """All arithmetic has explicit outward rounding and exceptional-state traps."""
    return Context(
        prec=INTERVAL_DIGITS,
        rounding=rounding,
        Emin=-999999,
        Emax=999999,
        clamp=0,
        traps=[Clamped, DivisionByZero, InvalidOperation, Overflow, Subnormal, Underflow],
    )


def interval_work(red: int, white: int, draws: int, threshold: int, odds: float) -> int:
    if any(type(value) is not int for value in (red, white, draws, threshold)):
        raise ValueError("finite-urn counts must be integers")
    if min(red, white, draws, threshold) < 0 or red + white > MAX_POPULATION:
        raise ValueError("invalid finite-urn population or count")
    if draws > red + white or draws > MAX_DRAWS or threshold > red:
        raise ValueError("invalid draw count or threshold")
    if type(odds) is not float or not math.isfinite(odds) or odds <= 0:
        raise ValueError("odds must be a finite positive binary64 observation")
    if threshold <= max(0, draws - white) or threshold > min(draws, red):
        return 0
    return sum(min(t, red) - max(0, t - white) + 1 for t in range(draws))


def interval_tail(
    red: int,
    white: int,
    draws: int,
    threshold: int,
    odds: float,
    *,
    max_states: int = MAX_STATES,
) -> Interval:
    """Outward enclosure by induction over backward conditional expectations.

    Write exact binary64 odds as integers A/B. The conditional expectation is
    (A*r*child_red + B*w*child_white)/(A*r+B*w). Both weights and denominator
    are exact integers. Nonnegative products, sum and division round outward.
    Terminal indicators and entire-support tails are exact. No cutoff,
    complement reconstruction, renormalization or empirical-error estimate.
    """
    work = interval_work(red, white, draws, threshold, odds)
    if type(max_states) is not int or not 0 < max_states <= MAX_STATES:
        raise ValueError("unsupported work limit")
    if work > max_states:
        raise ValueError("backward interval recurrence work limit exceeded")
    if threshold <= max(0, draws - white):
        return Decimal(1), Decimal(1)
    if threshold > min(draws, red):
        return Decimal(0), Decimal(0)

    down, up = directed_context(ROUND_FLOOR), directed_context(ROUND_CEILING)
    numerator, denominator = odds.as_integer_ratio()
    following = [
        (Decimal(int(k >= threshold)), Decimal(int(k >= threshold)))
        for k in range(min(draws, red) + 1)
    ]
    zero = Decimal(0)
    for drawn in range(draws - 1, -1, -1):
        current = [(zero, zero)] * (min(drawn, red) + 1)
        for selected in range(max(0, drawn - white), len(current)):
            red_weight = numerator * (red - selected)
            white_weight = denominator * (white - drawn + selected)
            total = Decimal(red_weight + white_weight)
            red_decimal, white_decimal = Decimal(red_weight), Decimal(white_weight)
            lower = down.multiply(white_decimal, following[selected][0])
            upper = up.multiply(white_decimal, following[selected][1])
            if selected < red:
                lower = down.add(lower, down.multiply(red_decimal, following[selected + 1][0]))
                upper = up.add(upper, up.multiply(red_decimal, following[selected + 1][1]))
            lower, upper = down.divide(lower, total), up.divide(upper, total)
            if (
                not lower.is_finite()
                or not upper.is_finite()
                or lower < 0
                or lower > 1
                or lower > upper
            ):
                raise ArithmeticError("invalid outward conditional-probability enclosure")
            current[selected] = lower, upper
        following = current
    return following[0]


def bh_bound(values: list[Decimal], rounding: str) -> list[Decimal]:
    """Outward BH at one coordinatewise family endpoint, in original row order.

    BH is coordinatewise monotone: q_i=min(1,min_k n*max(p_i,p_(k))/k).
    Each order statistic and max is monotone. Lower and upper families may
    therefore be sorted separately, preserving every original term.
    """
    if not values or any(not value.is_finite() or value < 0 for value in values):
        raise ValueError("invalid complete probability family")
    if rounding not in (ROUND_FLOOR, ROUND_CEILING):
        raise ValueError("BH requires an outward rounding direction")
    context = directed_context(rounding)
    order = sorted(range(len(values)), key=lambda index: (values[index], index))
    result = [Decimal(0)] * len(values)
    previous, count = Decimal(1), Decimal(len(values))
    for rank in range(len(order) - 1, -1, -1):
        index = order[rank]
        value = context.divide(context.multiply(values[index], count), Decimal(rank + 1))
        previous = min(previous, value)
        result[index] = previous
    return result


def interval_comparison(observed: float, bounds: Interval) -> tuple[bool, Decimal]:
    """Conservative unchanged absolute-OR-relative test over the whole interval."""
    if not math.isfinite(observed):
        raise ValueError("nonfinite candidate observation")
    lower, upper = bounds
    if not lower.is_finite() or not upper.is_finite() or not 0 <= lower <= upper:
        raise ValueError("invalid comparison interval")
    down, up = directed_context(ROUND_FLOOR), directed_context(ROUND_CEILING)
    point = Decimal.from_float(observed)
    # Ceil of a negative difference followed by abs would underestimate error.
    error = max(up.subtract(point, lower), up.subtract(upper, point), Decimal(0))
    relative_allowance = down.multiply(NATIVE_TOLERANCE, max(point.copy_abs(), lower))
    return error <= max(NATIVE_TOLERANCE, relative_allowance), error


def interval_decision(bounds: Interval) -> bool | None:
    lower, upper = bounds
    if upper <= DECISION_THRESHOLD:
        return True
    if lower > DECISION_THRESHOLD:
        return False
    return None


def native_request(
    parameter: dict[str, str], population: int, selected_genes: int
) -> tuple[int, int, int, int, float]:
    red, draws = integer(parameter["N"]), integer(parameter["draws"])
    threshold = integer(parameter["native_integer_DE"])
    fractional, odds = finite(parameter["fractional_DE"]), finite(parameter["odds"])
    if red > population or draws != selected_genes or not 0 <= fractional <= red:
        raise ValueError("inconsistent exported finite-urn request")
    if math.floor(fractional) != threshold:
        raise ValueError("exported integer DE does not match native floor coercion")
    return red, population - red, draws, threshold, odds


def family_interval_report(exchange: Path) -> dict[str, Json]:
    """Bound every original request without changing the native acceptance gate."""
    snapshot = receive_exchange(exchange)
    try:
        exploratory = build_report(exchange, snapshot=snapshot)
    except (ArithmeticError, KeyError, ValueError) as error:
        exploratory = {
            "schema": "meth-enrichment-decimal-diagnostic-v1",
            "diagnostic_only": True,
            "acceptance": False,
            "status": "error",
            "error_type": type(error).__name__,
            "error": str(error),
        }
    population, selected = snapshot.population, snapshot.selected_genes
    parameters, rust, native = snapshot.parameters, snapshot.rust, snapshot.native
    family_data = read_bytes(exchange / "rust-recurrence-family.tsv")
    family = index_rows(read_tsv(family_data, FAMILY_COLUMNS))
    tested = [key for key, row in parameters.items() if row["disposition"] == "tested"]
    if list(rust) != tested or list(native) != tested or list(family) != tested:
        raise ValueError("full family rows are missing, reordered or duplicated")
    requests = {key: native_request(parameters[key], population, selected) for key in tested}
    work_counts = [interval_work(*request) for request in requests.values()]
    if any(count > MAX_STATES for count in work_counts):
        raise ValueError("native-family request exceeds interval work limit")
    if sum(work_counts) > MAX_FAMILY_STATES:
        raise ValueError("complete native family exceeds aggregate interval work limit")

    up = directed_context(ROUND_CEILING)
    results: dict[tuple[str, str], dict[str, Json]] = {}
    intervals: dict[tuple[str, str], Interval] = {}
    failures = compared_p = compared_fdr = 0
    maximum_width = maximum_p_error = maximum_fdr_error = Decimal(0)
    for key, parameter in parameters.items():
        result: dict[str, Json] = {
            "collection": key[0],
            "set_id": key[1],
            "disposition": parameter["disposition"],
        }
        results[key] = result
        if parameter["disposition"] != "tested":
            result["status"] = "no_gene_in_tested_universe"
            continue
        request = requests[key]
        result.update(
            request={
                "red": request[0],
                "white": request[1],
                "draws": request[2],
                "threshold": request[3],
                "fractional_de_exported": parameter["fractional_DE"],
                "odds_exported": parameter["odds"],
                "odds_binary64_hex": request[4].hex(),
            },
            rust_probability=rust[key]["recurrence_p"],
            rust_probability_status=rust[key]["recurrence_status"],
            rust_fdr=family[key]["recurrence_fdr"],
            rust_fdr_status=family[key]["status"],
            native_finest_probability=native[key]["finest_direct"],
            native_finest_status=native[key]["finest_status"],
        )
        try:
            bounds = interval_tail(*request)
        except (ArithmeticError, ValueError) as error:
            result.update(status="interval_error", error=str(error))
            failures += 1
            continue
        lower, upper = bounds
        intervals[key] = bounds
        width = up.subtract(upper, lower)
        maximum_width = max(maximum_width, width)
        result.update(
            status="computed",
            probability_lower=str(lower),
            probability_upper=str(upper),
            interval_width=str(width),
        )
        if width > INTERVAL_WIDTH_LIMIT:
            failures += 1
            result["status"] = "interval_too_wide"
        if rust[key]["recurrence_status"] == "computed":
            probability = finite(rust[key]["recurrence_p"])
            if not 0 <= probability <= 1:
                raise ValueError("Rust candidate probability is outside [0, 1]")
            matches, error = interval_comparison(probability, bounds)
            compared_p += 1
            maximum_p_error = max(maximum_p_error, error)
            result["rust_probability_within_tolerance"] = matches
            result["rust_probability_maximum_error"] = str(error)
            failures += int(not matches)
        elif rust[key]["recurrence_p"] == "NA":
            result["rust_probability_within_tolerance"] = False
            failures += 1
        else:
            raise ValueError("ambiguous Rust candidate probability/status")

    family_counts: dict[str, Json] = {}
    native_counts: dict[str, Json] = {}
    adjusted_counts: dict[str, Json] = {}
    for collection in ("GO", "Reactome"):
        keys = [key for key in tested if key[0] == collection]
        family_counts[collection] = len(keys)
        if not keys:
            raise ValueError("expected complete GO and Reactome families")
        observed_fdr: dict[str, list[float]] = {
            "rust": [],
            "native_raw": [],
            "native_received": [],
        }
        for key in keys:
            value, status = family[key]["recurrence_fdr"], family[key]["status"]
            if status == "computed":
                observed_fdr["rust"].append(finite(value))
            elif status != "error:incomplete_family" or value != "NA":
                raise ValueError("ambiguous Rust candidate FDR/status")
            observed_fdr["native_raw"].append(finite(parameters[key]["raw_fdr"]))
            observed_fdr["native_received"].append(finite(parameters[key]["received_fdr"]))
        if any(not 0 <= value <= 1 for values in observed_fdr.values() for value in values):
            raise ValueError("observed adjusted value is outside [0, 1]")
        complete = all(len(values) == len(keys) for values in observed_fdr.values())
        all_unit = complete and all(
            value == 1 for values in observed_fdr.values() for value in values
        )
        adjusted_counts[collection] = {
            "terms": len(keys),
            "status": "complete" if complete else "incomplete",
            "observations": {
                source: {
                    "observed": len(values),
                    "unavailable": len(keys) - len(values),
                    "nonunit": sum(value != 1 for value in values),
                    "significant": sum(value <= 0.05 for value in values),
                }
                for source, values in observed_fdr.items()
            },
            "fixture_limitation": (
                "All Rust, native raw and native received adjusted values equal one. "
                "This family does not exercise nontrivial adjusted values or the significance "
                "boundary; separate exact positive controls cover those paths."
                if all_unit
                else None
            ),
        }
        native_unavailable = interval_unavailable = native_mismatches = 0
        for key in keys:
            if native[key]["finest_status"] == "computed":
                value = finite(native[key]["finest_direct"])
                if key in intervals:
                    matches, error = interval_comparison(value, intervals[key])
                    results[key]["native_finest_comparison"] = {
                        "within_tolerance": matches,
                        "maximum_error": str(error),
                    }
                    native_mismatches += int(not matches)
                else:
                    interval_unavailable += 1
            elif (
                native[key]["finest_status"].startswith("error:")
                and native[key]["finest_direct"] == "NA"
            ):
                native_unavailable += 1
            else:
                raise ValueError("ambiguous native diagnostic value/status")
        native_counts[collection] = {
            "terms": len(keys),
            "unavailable": native_unavailable,
            "interval_unavailable": interval_unavailable,
            "mismatches": native_mismatches,
        }
        if any(key not in intervals for key in keys):
            for key in keys:
                results[key]["fdr_status"] = "held_incomplete_interval_family"
            failures += 1
            continue
        lower_fdr = bh_bound([intervals[key][0] for key in keys], ROUND_FLOOR)
        upper_fdr = bh_bound([intervals[key][1] for key in keys], ROUND_CEILING)

        for key, lower, upper in zip(keys, lower_fdr, upper_fdr, strict=True):
            bounds = lower, upper
            result = results[key]
            decision = interval_decision(bounds)
            result.update(
                fdr_status="computed",
                fdr_lower=str(lower),
                fdr_upper=str(upper),
                bounded_significant=decision,
            )
            if family[key]["status"] == "computed":
                observed = finite(family[key]["recurrence_fdr"])
                if not 0 <= observed <= 1:
                    raise ValueError("Rust candidate FDR is outside [0, 1]")
                matches, error = interval_comparison(observed, bounds)
                compared_fdr += 1
                maximum_fdr_error = max(maximum_fdr_error, error)
                same_decision = decision is not None and decision == (observed <= 0.05)
                result.update(
                    rust_fdr_within_tolerance=matches,
                    rust_fdr_maximum_error=str(error),
                    rust_decision_matches=same_decision,
                )
                failures += int(not matches) + int(not same_decision)
            elif (
                family[key]["status"] == "error:incomplete_family"
                and family[key]["recurrence_fdr"] == "NA"
            ):
                result["rust_fdr_within_tolerance"] = False
                result["rust_decision_matches"] = False
                failures += 1
            else:
                raise ValueError("ambiguous Rust candidate FDR/status")
            native_fdr = finite(parameters[key]["received_fdr"])
            matches, error = interval_comparison(native_fdr, bounds)
            result["native_received_fdr_comparison"] = {
                "within_tolerance": matches,
                "maximum_error": str(error),
                "decision_matches": decision is not None and decision == (native_fdr <= 0.05),
            }

    rows: list[Json] = list(results.values())
    input_files: dict[str, Json] = dict(snapshot.inputs)
    exploratory_failed = exploratory["status"] != "complete"
    input_files["rust-recurrence-family.tsv"] = file_identity(family_data)
    return {
        "schema": "meth-enrichment-directed-interval-v1",
        "diagnostic_only": True,
        "acceptance": False,
        "standalone_native_replacement_qualified": False,
        "scientific_admission": False,
        "status": "complete" if failures == 0 and not exploratory_failed else "comparison_failed",
        "fixture_mathematical_comparison_passed": failures == 0,
        "failure_observations": failures + int(exploratory_failed),
        "scope": "all original frozen native-family inclusive-tail requests, exact binary64 odds",
        "enclosure_basis": (
            "backward nonnegative conditional expectations with outward Decimal arithmetic"
        ),
        "enclosure_limit": (
            "conditional on correctly rounded Decimal; not a formal runtime verification"
        ),
        "precision_digits": INTERVAL_DIGITS,
        "maximum_interval_width": str(maximum_width) if intervals else None,
        "interval_width_limit": str(INTERVAL_WIDTH_LIMIT),
        "rust_probability_comparisons": compared_p,
        "maximum_rust_probability_error": str(maximum_p_error) if compared_p else None,
        "rust_fdr_comparisons": compared_fdr,
        "maximum_rust_fdr_error": str(maximum_fdr_error) if compared_fdr else None,
        "native_tolerance": "unchanged absolute-OR-relative 1e-12",
        "decision_threshold_binary64_hex": (0.05).hex(),
        "decision_threshold_exact_decimal": str(DECISION_THRESHOLD),
        "input_tested_terms": len(tested),
        "input_family_counts": family_counts,
        "input_empty_sets": len(parameters) - len(tested),
        "state_updates": sum(work_counts),
        "maximum_states_per_evaluation": MAX_STATES,
        "maximum_family_state_updates": MAX_FAMILY_STATES,
        "maximum_draws": MAX_DRAWS,
        "source_revision_reported_by_github": os.environ.get("GITHUB_SHA"),
        "python_version": sys.version,
        "input_files": input_files,
        "source_files": snapshot.sources,
        "native_metadata": {key: value for key, value in snapshot.metadata.items()},
        "native_finest_probability_comparisons": native_counts,
        "adjusted_value_coverage": adjusted_counts,
        "rows": rows,
        "exploratory_diagnostic": exploratory,
    }


def diagnostic_cli(arguments: list[str], *, family_bounds: bool = False) -> int:
    if len(arguments) != 2:
        mode = "--native-family-bounds" if family_bounds else "--native-diagnostic"
        raise ValueError(f"usage: {mode} EXCHANGE_DIR REPORT_PATH")
    exchange, output = (Path(argument).resolve() for argument in arguments)
    if output.is_relative_to(exchange):
        raise ValueError("diagnostic report must not modify the native exchange")
    status = 0
    try:
        report = family_interval_report(exchange) if family_bounds else build_report(exchange)
        if report["status"] != "complete":
            status = 1
    except (ArithmeticError, KeyError, OSError, ValueError, csv.Error) as error:
        report = {
            "schema": (
                "meth-enrichment-directed-interval-v1"
                if family_bounds
                else "meth-enrichment-decimal-diagnostic-v1"
            ),
            "diagnostic_only": True,
            "acceptance": False,
            "status": "error",
            "error_type": type(error).__name__,
            "error": str(error),
        }
        status = 1
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return status


def enumerated_tail(red: int, white: int, draws: int, threshold: int, odds: float) -> Fraction:
    """Exact ordered draw paths, used only for tiny independent test controls."""
    if draws > 6:
        raise ValueError("exact enumeration control is limited to six draws")
    weight = Fraction.from_float(odds)
    total = Fraction(0)
    for sequence in product((False, True), repeat=draws):
        red_left, white_left = red, white
        probability = Fraction(1)
        for choose_red in sequence:
            if (choose_red and red_left == 0) or (not choose_red and white_left == 0):
                probability = Fraction(0)
                break
            denominator = red_left * weight + white_left
            if choose_red:
                probability *= red_left * weight / denominator
                red_left -= 1
            else:
                probability *= white_left / denominator
                white_left -= 1
        if sum(sequence) >= threshold:
            total += probability
    return total


class DecimalTailTests(unittest.TestCase):
    def assert_encloses(self, bounds: Interval, expected: Fraction) -> None:
        lower, upper = bounds
        self.assertLessEqual(Fraction(lower), expected)
        self.assertGreaterEqual(Fraction(upper), expected)
        width = directed_context(ROUND_CEILING).subtract(upper, lower)
        self.assertLessEqual(width, INTERVAL_WIDTH_LIMIT)

    def test_outward_enclosure_extreme_odds_and_ambient_context(self) -> None:
        for odds in (0.1, math.ulp(0.0), sys.float_info.max):
            expected = enumerated_tail(2, 3, 3, 2, odds)
            with localcontext(Context(prec=3, Emin=-9, Emax=9, traps=[Inexact])) as ambient:
                bounds = interval_tail(2, 3, 3, 2, odds)
                self.assertEqual(ambient.prec, 3)
            self.assert_encloses(bounds, expected)
        lower, upper = interval_tail(1, 1, 1, 1, 2.0)
        self.assertLess(Fraction(lower), Fraction(2, 3))
        self.assertGreater(Fraction(upper), Fraction(2, 3))
        self.assertNotEqual(lower, upper)
        for red, white, draws, threshold, answer in (
            (0, 0, 0, 0, 1),
            (4, 0, 3, 3, 1),
            (4, 0, 3, 4, 0),
            (0, 4, 3, 0, 1),
            (3, 4, 0, 1, 0),
            (3, 4, 7, 3, 1),
        ):
            self.assertEqual(interval_tail(red, white, draws, threshold, 2.0), (answer, answer))
        for odds in (0.0, -1.0, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                interval_tail(2, 2, 2, 1, odds)
        for limit in (0, 2, MAX_STATES + 1, True):
            with self.assertRaises(ValueError):
                interval_tail(2, 2, 2, 1, 1.0, max_states=limit)
        self.assertEqual(interval_work(2, 2, 2, 0, 1.0), 0)
        self.assertEqual(interval_work(2, 2, 2, 1, 1.0), 3)

    def test_bh_encloses_exact_ties_permutations_and_overlapping_ranks(self) -> None:
        values = [Decimal(".01"), Decimal(".04"), Decimal(".03"), Decimal(".002"), Decimal(".5")]
        expected = [
            Fraction(1, 40),
            Fraction(1, 20),
            Fraction(1, 20),
            Fraction(1, 100),
            Fraction(1, 2),
        ]
        for order in permutations(range(len(values))):
            lower = bh_bound([values[index] for index in order], ROUND_FLOOR)
            upper = bh_bound([values[index] for index in order], ROUND_CEILING)
            for position, index in enumerate(order):
                self.assert_encloses((lower[position], upper[position]), expected[index])
        low = [Decimal(".02"), Decimal(".01"), Decimal(".04")]
        high = [Decimal(".06"), Decimal(".05"), Decimal(".07")]
        lower, upper = bh_bound(low, ROUND_FLOOR), bh_bound(high, ROUND_CEILING)
        for choices in product((False, True), repeat=3):
            points = [Fraction(high[i] if choice else low[i]) for i, choice in enumerate(choices)]
            # Independent exact-rational order-statistic identity, including ties.
            for index, point in enumerate(points):
                adjusted = min(
                    [Fraction(1)]
                    + [
                        len(points) * max(point, value) / sum(p <= value for p in points)
                        for value in set(points)
                    ]
                )
                self.assertLessEqual(Fraction(lower[index]), adjusted)
                self.assertGreaterEqual(Fraction(upper[index]), adjusted)
        ties = [Decimal(".1"), Decimal(".1"), Decimal(".5")]
        for lower, upper, expected in zip(
            bh_bound(ties, ROUND_FLOOR),
            bh_bound(ties, ROUND_CEILING),
            (Fraction(3, 20), Fraction(3, 20), Fraction(1, 2)),
            strict=True,
        ):
            self.assert_encloses((lower, upper), expected)
        with self.assertRaises(ValueError):
            bh_bound([], ROUND_FLOOR)
        with self.assertRaises(ValueError):
            bh_bound([Decimal("NaN")], ROUND_CEILING)

    def test_interval_comparison_and_exact_decision_boundary(self) -> None:
        bounds = Decimal(".5"), Decimal(".5")
        for observed in (math.nextafter(0.5, 0), math.nextafter(0.5, 1)):
            matches, error = interval_comparison(observed, bounds)
            self.assertTrue(matches)
            self.assertGreaterEqual(
                Fraction(error), abs(Fraction.from_float(observed) - Fraction(1, 2))
            )
        self.assertFalse(interval_comparison(0.500000000002, bounds)[0])
        self.assertTrue(interval_comparison(2.0000000000015, (Decimal(2), Decimal(2)))[0])
        self.assertFalse(interval_comparison(0.5, (Decimal(".49"), Decimal(".51")))[0])
        down, up = directed_context(ROUND_FLOOR), directed_context(ROUND_CEILING)
        low = down.subtract(DECISION_THRESHOLD, Decimal("1e-70"))
        high = up.add(DECISION_THRESHOLD, Decimal("1e-70"))
        self.assertIsNone(interval_decision((low, high)))
        self.assertTrue(interval_decision((low, DECISION_THRESHOLD)))
        self.assertFalse(interval_decision((high, high)))
        self.assertTrue(interval_decision((Decimal(".05"), Decimal(".05"))))
        with self.assertRaises(ValueError):
            interval_comparison(math.nan, bounds)
        with self.assertRaises(ValueError):
            interval_comparison(0.5, (Decimal(".6"), Decimal(".4")))

    def assert_fraction(self, actual: Decimal, expected: Fraction, digits: int = 80) -> None:
        with localcontext(Context(prec=digits)):
            exact = Decimal(expected.numerator) / Decimal(expected.denominator)
            self.assertLessEqual(abs(actual - exact), Decimal(10) ** -(digits - 10))

    def test_small_ordered_draw_enumeration(self) -> None:
        for red, white in ((1, 1), (2, 1), (2, 3), (3, 2)):
            for draws in range(red + white + 1):
                for odds in (0.5, 1.0, 2.0):
                    for threshold in range(red + 1):
                        with self.subTest(request=(red, white, draws, threshold, odds)):
                            expected = enumerated_tail(red, white, draws, threshold, odds)
                            actual = backward_tail(red, white, draws, threshold, odds)
                            self.assert_fraction(actual, expected)
                            self.assert_encloses(
                                interval_tail(red, white, draws, threshold, odds), expected
                            )

    def test_known_answers_and_deterministic_support(self) -> None:
        self.assert_fraction(backward_tail(1, 2, 2, 1, 2.0), Fraction(5, 6))
        self.assert_fraction(backward_tail(1, 1, 1, 1, 2.0), Fraction(2, 3))
        self.assert_fraction(backward_tail(2, 2, 2, 1, 2.0), Fraction(14, 15))
        self.assert_fraction(backward_tail(2, 2, 2, 2, 2.0), Fraction(1, 3))
        self.assert_fraction(backward_tail(5, 7, 4, 2, 1.0), Fraction(19, 33))
        for red, white, draws, threshold, expected in (
            (0, 0, 0, 0, 1),
            (4, 0, 3, 3, 1),
            (4, 0, 3, 4, 0),
            (0, 4, 3, 0, 1),
            (3, 4, 0, 1, 0),
            (3, 4, 7, 3, 1),
        ):
            with self.subTest(request=(red, white, draws, threshold)):
                self.assertEqual(backward_tail(red, white, draws, threshold, 2.0), expected)

    def test_large_central_hypergeometric_control_at_both_precisions(self) -> None:
        red, white, draws, threshold = 1828, 1078, 180, 115
        numerator = sum(
            math.comb(red, k) * math.comb(white, draws - k)
            for k in range(threshold, min(draws, red) + 1)
        )
        expected = Fraction(numerator, math.comb(red + white, draws))
        for digits in PRECISIONS:
            self.assert_fraction(
                backward_tail(red, white, draws, threshold, 1.0, digits=digits), expected, digits
            )
        self.assert_encloses(interval_tail(red, white, draws, threshold, 1.0), expected)

    def test_exact_binary64_odds_and_context_isolation(self) -> None:
        odds = 0.1
        expected = Fraction.from_float(odds) / (1 + Fraction.from_float(odds))
        with localcontext(Context(prec=9)):
            result = backward_tail(1, 1, 1, 1, odds)
            self.assertEqual(Decimal(1) / Decimal(7), Decimal("0.142857143"))
        self.assert_fraction(result, expected)
        self.assertNotEqual(Decimal.from_float(odds), Decimal("0.1"))

    def test_invalid_requests_and_hard_work_limits(self) -> None:
        for red, white, draws, threshold in (
            (-1, 2, 1, 0),
            (2, -1, 1, 0),
            (2, 2, -1, 0),
            (2, 2, 1, -1),
            (2, 2, 5, 0),
            (2, 2, 1, 3),
            (MAX_POPULATION, 1, 1, 0),
            (MAX_DRAWS + 1, 1, MAX_DRAWS + 1, 0),
            (True, 2, 1, 0),
        ):
            with (
                self.subTest(request=(red, white, draws, threshold)),
                self.assertRaises(ValueError),
            ):
                backward_tail(red, white, draws, threshold, 1.0)
        for odds in (0.0, -1.0, math.inf, math.nan):
            with self.subTest(odds=odds), self.assertRaises(ValueError):
                backward_tail(2, 2, 1, 1, odds)
        for digits in (79, 121):
            with self.assertRaises(ValueError):
                backward_tail(2, 2, 1, 1, 1.0, digits=digits)
        for limit in (0, 2, MAX_STATES + 1):
            with self.assertRaises(ValueError):
                backward_tail(2, 2, 2, 1, 1.0, max_states=limit)

    def test_tsv_identity_and_numeric_rejections(self) -> None:
        columns = ("collection", "set_id")
        for data in (b"", b"wrong\n", b"collection\tset_id\nGO\n", b"collection\tset_id\nGO\t\0\n"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_tsv(data, columns)
        duplicate = read_tsv(b"collection\tset_id\nGO\ta\nGO\ta\n", columns)
        with self.assertRaises(ValueError):
            index_rows(duplicate)
        for token in ("-1", "1.5", "NaN", "+2", "99999999999"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                integer(token)
        for token in ("NA", "nan", "inf"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                finite(token)

    def test_report_retains_full_inputs_and_never_accepts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            exchange = Path(directory) / "exchange"
            exchange.mkdir()
            records: dict[str, list[dict[str, str]]] = {name: [] for name in COLUMNS}
            metadata = {
                "schema": "meth-enrichment-exchange-v1",
                "genes": "4",
                "selected_genes": "2",
                "generator_sha256": hashlib.sha256(
                    read_bytes(ROOT / "scripts/tests/meth_enrichment_reference.R")
                ).hexdigest(),
            }
            records["metadata.tsv"] = [
                {"key": key, "value": value} for key, value in metadata.items()
            ]
            identifiers = [(collection, set_id) for collection, set_id, _ in CASES]
            identifiers.append(("GO", "unselected-control"))
            for collection, set_id in identifiers:
                parameter = dict.fromkeys(COLUMNS["set-intermediates.tsv"], "0")
                parameter.update(
                    collection=collection,
                    set_id=set_id,
                    disposition="tested",
                    N="2",
                    fractional_DE="1.5",
                    native_integer_DE="1",
                    draws="2",
                    odds="2",
                    received_p="0.93333333333333335",
                    raw_fdr="0.93333333333333335",
                    received_fdr="0.93333333333333335",
                )
                records["set-intermediates.tsv"].append(parameter)
                rust = dict.fromkeys(COLUMNS["rust-tail-diagnostics.tsv"], "0.93333333333333335")
                rust.update(
                    collection=collection,
                    set_id=set_id,
                    recurrence_status="computed",
                    native_fallback="false",
                )
                records["rust-tail-diagnostics.tsv"].append(rust)
                native = dict.fromkeys(
                    COLUMNS["native-tail-convergence.tsv"], "0.93333333333333335"
                )
                native.update(collection=collection, set_id=set_id)
                for field in (
                    "default_status",
                    "precise_sum_status",
                    "tighter_status",
                    "finest_status",
                ):
                    native[field] = "computed"
                records["native-tail-convergence.tsv"].append(native)
            for name, columns in COLUMNS.items():
                with (exchange / name).open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                    writer.writerow(columns)
                    writer.writerows([row[column] for column in columns] for row in records[name])
            (exchange / "sha256sums.txt").write_text(
                "invented control manifest\n", encoding="utf-8"
            )
            report = build_report(exchange)
            self.assertIs(report["diagnostic_only"], True)
            self.assertIs(report["acceptance"], False)
            self.assertEqual(report["status"], "complete")
            self.assertEqual(report["selected_cases"], 5)
            self.assertEqual(report["input_tested_terms"], 6)
            self.assertEqual(report["input_empty_sets"], 0)
            cases = report["cases"]
            self.assertIsInstance(cases, list)
            if not isinstance(cases, list):
                self.fail("case report is not a list")
            self.assertEqual(len(cases), 5)
            json.dumps(report, allow_nan=False)
            source_before = {
                name: read_bytes(exchange / name) for name in (*COLUMNS, "sha256sums.txt")
            }
            output = Path(directory) / "report.json"
            self.assertEqual(diagnostic_cli([str(exchange), str(output)]), 0)
            self.assertTrue(output.is_file())
            self.assertEqual(
                source_before,
                {name: read_bytes(exchange / name) for name in (*COLUMNS, "sha256sums.txt")},
            )
            with self.assertRaises(FileExistsError):
                diagnostic_cli([str(exchange), str(output)])
            with self.assertRaises(ValueError):
                diagnostic_cli([str(exchange), str(exchange / "report.json")])
            family_path = exchange / "rust-recurrence-family.tsv"
            family_text = (
                "\t".join(FAMILY_COLUMNS)
                + "\n"
                + "".join(
                    f"{collection}\t{set_id}\t0.93333333333333335\tcomputed\n"
                    for collection, set_id in identifiers
                )
            )
            family_path.write_text(family_text, encoding="utf-8")
            bounded = family_interval_report(exchange)
            self.assertEqual(bounded["status"], "complete")
            self.assertEqual(bounded["rust_probability_comparisons"], 6)
            self.assertEqual(bounded["rust_fdr_comparisons"], 6)
            self.assertIs(bounded["acceptance"], False)
            self.assertIs(bounded["standalone_native_replacement_qualified"], False)
            rows = bounded["rows"]
            if not isinstance(rows, list):
                self.fail("full-family rows are missing")
            self.assertEqual(
                [(row["collection"], row["set_id"]) for row in rows if isinstance(row, dict)],
                identifiers,
            )

            def assert_adjusted_counts(
                report: dict[str, Json],
                *,
                unit: bool = False,
                significant: bool = False,
                held_go: bool = False,
            ) -> None:
                coverage = report["adjusted_value_coverage"]
                if not isinstance(coverage, dict):
                    self.fail("adjusted-value coverage is missing")
                for collection, count in (("GO", 5), ("Reactome", 1)):
                    details = coverage[collection]
                    if not isinstance(details, dict):
                        self.fail("adjusted-value family coverage is missing")
                    held = held_go and collection == "GO"
                    self.assertEqual(details["terms"], count)
                    self.assertEqual(details["status"], "incomplete" if held else "complete")
                    self.assertEqual(
                        details["observations"],
                        {
                            source: {
                                "observed": 0 if held and source == "rust" else count,
                                "unavailable": count if held and source == "rust" else 0,
                                "nonunit": 0 if unit or (held and source == "rust") else count,
                                "significant": (
                                    count if significant and not (held and source == "rust") else 0
                                ),
                            }
                            for source in ("rust", "native_raw", "native_received")
                        },
                    )
                    if unit and not held:
                        self.assertIsInstance(details["fixture_limitation"], str)
                    else:
                        self.assertIsNone(details["fixture_limitation"])

            assert_adjusted_counts(bounded)
            # Invented complete families: exact support gives 1; two red draws
            # at odds 1/4 give (1/5)*(1/9)=1/45. Equal p values retain their BH.
            probability_fields = {
                "raw_p",
                "received_p",
                "raw_fdr",
                "received_fdr",
                "native_raw_p",
                "native_received_p",
                "recurrence_p",
                "precise_native_p",
                "default_direct",
                "precise_sum",
                "tighter_direct",
                "finest_direct",
            }
            for threshold, odds, probability, unit, significant in (
                ("0", "2", "1", True, False),
                ("2", "0.25", "0.022222222222222223", False, True),
            ):
                for name, columns in COLUMNS.items():
                    if name == "metadata.tsv":
                        continue
                    with (exchange / name).open("w", encoding="utf-8", newline="") as stream:
                        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                        writer.writerow(columns)
                        for original in records[name]:
                            row = dict(original)
                            for field in probability_fields.intersection(row):
                                row[field] = probability
                            if name == "set-intermediates.tsv":
                                row.update(
                                    fractional_DE=threshold,
                                    native_integer_DE=threshold,
                                    odds=odds,
                                )
                            writer.writerow([row[column] for column in columns])
                family_path.write_text(
                    family_text.replace("0.93333333333333335", probability), encoding="utf-8"
                )
                control = family_interval_report(exchange)
                self.assertEqual(control["status"], "complete")
                self.assertIs(control["fixture_mathematical_comparison_passed"], True)
                assert_adjusted_counts(control, unit=unit, significant=significant)
            for name, data in source_before.items():
                (exchange / name).write_bytes(data)
            family_path.write_text(family_text, encoding="utf-8")
            captured: dict[str, bytes] = {}
            original_read = read_bytes
            snapshot_names = (*COLUMNS, "sha256sums.txt", "rust-recurrence-family.tsv")

            def read_once(path: Path) -> bytes:
                data = original_read(path)
                if path.parent == exchange and path.name in snapshot_names:
                    if path.name in captured:
                        raise ValueError("exchange was read twice after its identity was bound")
                    captured[path.name] = data
                    path.write_bytes(b"changed after the sole validated read\n")
                return data

            try:
                with patch(__name__ + ".read_bytes", side_effect=read_once):
                    single_read = family_interval_report(exchange)
            finally:
                for name, data in captured.items():
                    (exchange / name).write_bytes(data)
            self.assertCountEqual(captured, snapshot_names)
            self.assertEqual(single_read["status"], "complete")
            identities = single_read["input_files"]
            if not isinstance(identities, dict):
                self.fail("input identities are missing")
            for name, data in captured.items():
                self.assertEqual(identities[name], file_identity(data))
            family_output = Path(directory) / "family.json"
            self.assertEqual(
                diagnostic_cli([str(exchange), str(family_output)], family_bounds=True), 0
            )
            with self.assertRaises(FileExistsError):
                diagnostic_cli([str(exchange), str(family_output)], family_bounds=True)
            with patch.dict(globals(), {"MAX_FAMILY_STATES": 0}):
                with self.assertRaises(ValueError):
                    family_interval_report(exchange)
            with patch(__name__ + ".interval_tail", side_effect=ArithmeticError("injected")):
                failed = family_interval_report(exchange)
            self.assertEqual(failed["status"], "comparison_failed")
            self.assertIsNone(failed["maximum_interval_width"])
            self.assertEqual(failed["input_tested_terms"], 6)
            self.assertEqual(failed["rust_probability_comparisons"], 0)
            reordered = family_text.splitlines()
            family_path.write_text(
                reordered[0] + "\n" + "\n".join(reversed(reordered[1:])) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                family_interval_report(exchange)
            family_path.write_text(family_text, encoding="utf-8")
            empty = dict.fromkeys(COLUMNS["set-intermediates.tsv"], "NA")
            empty.update(
                collection="GO",
                set_id="empty-control",
                disposition="no_gene_in_tested_universe",
                N="0",
            )
            with (exchange / "set-intermediates.tsv").open("a", encoding="utf-8") as stream:
                stream.write(
                    "\t".join(empty[column] for column in COLUMNS["set-intermediates.tsv"]) + "\n"
                )
            bounded = family_interval_report(exchange)
            self.assertEqual(bounded["input_empty_sets"], 1)
            self.assertEqual(bounded["input_tested_terms"], 6)
            self.assertEqual(bounded["status"], "complete")
            rust_path = exchange / "rust-tail-diagnostics.tsv"
            original_rust = rust_path.read_text(encoding="utf-8")
            rust_rows = read_tsv(read_bytes(rust_path), COLUMNS["rust-tail-diagnostics.tsv"])
            rust_rows[0].update(recurrence_p="NA", recurrence_status="WorkLimit")
            with rust_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                writer.writerow(COLUMNS["rust-tail-diagnostics.tsv"])
                writer.writerows(
                    [row[column] for column in COLUMNS["rust-tail-diagnostics.tsv"]]
                    for row in rust_rows
                )
            family_path.write_text(
                "\t".join(FAMILY_COLUMNS)
                + "\n"
                + "".join(
                    f"{collection}\t{set_id}\t"
                    + (
                        "NA\terror:incomplete_family\n"
                        if collection == "GO"
                        else "0.93333333333333335\tcomputed\n"
                    )
                    for collection, set_id in identifiers
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                build_report(exchange)
            held = family_interval_report(exchange)
            self.assertEqual(held["status"], "comparison_failed")
            self.assertEqual(held["input_tested_terms"], 6)
            self.assertEqual(held["input_empty_sets"], 1)
            self.assertEqual(held["rust_probability_comparisons"], 5)
            assert_adjusted_counts(held, held_go=True)
            rust_path.write_text(original_rust, encoding="utf-8")
            family_path.write_text(family_text, encoding="utf-8")
            native_path = exchange / "native-tail-convergence.tsv"
            native_rows = read_tsv(read_bytes(native_path), COLUMNS["native-tail-convergence.tsv"])
            native_rows[0].update(finest_direct="NA", finest_status="error:injected_unavailable")
            with native_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
                writer.writerow(COLUMNS["native-tail-convergence.tsv"])
                writer.writerows(
                    [row[column] for column in COLUMNS["native-tail-convergence.tsv"]]
                    for row in native_rows
                )
            with self.assertRaises(ValueError):
                build_report(exchange)
            native_held = family_interval_report(exchange)
            self.assertEqual(native_held["status"], "comparison_failed")
            self.assertIs(native_held["fixture_mathematical_comparison_passed"], True)
            self.assertEqual(native_held["input_tested_terms"], 6)
            self.assertEqual(native_held["input_empty_sets"], 1)
            counts = native_held["native_finest_probability_comparisons"]
            if not isinstance(counts, dict) or not isinstance(counts["GO"], dict):
                self.fail("native availability counts missing")
            self.assertEqual(counts["GO"]["terms"], 5)
            self.assertEqual(counts["GO"]["unavailable"], 1)
            (exchange / "native-tail-convergence.tsv").unlink()
            error_output = Path(directory) / "error.json"
            self.assertEqual(diagnostic_cli([str(exchange), str(error_output)]), 1)
            self.assertIn('"acceptance": false', error_output.read_text(encoding="utf-8"))
            self.assertIn('"status": "error"', error_output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--native-family-bounds"]:
        raise SystemExit(diagnostic_cli(sys.argv[2:], family_bounds=True))
    if sys.argv[1:2] == ["--native-diagnostic"]:
        raise SystemExit(diagnostic_cli(sys.argv[2:]))
    unittest.main()
