"""Independent, diagnostic-only finite-urn test oracle; no production imports.

Normal execution runs unittest. Explicit hosted diagnostics:
    python scripts/tests/test_meth_enrichment_contract.py \
        --native-diagnostic EXCHANGE_DIR REPORT_PATH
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
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from itertools import product
from pathlib import Path
from typing import TypeAlias

Json: TypeAlias = None | bool | int | float | str | list["Json"] | dict[str, "Json"]
Rows: TypeAlias = dict[tuple[str, str], dict[str, str]]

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


def build_report(exchange: Path) -> dict[str, Json]:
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
    for collection, set_id, _ in CASES:
        if (collection, set_id) not in tested:
            raise ValueError(f"fixed diagnostic case is absent: {collection}/{set_id}")

    sources: dict[str, Json] = {}
    generator_digest = ""
    for name in SOURCE_FILES:
        data = read_bytes(ROOT / name)
        sources[name] = file_identity(data)
        if name == "scripts/tests/meth_enrichment_reference.R":
            generator_digest = hashlib.sha256(data).hexdigest()
    if metadata.get("generator_sha256") != generator_digest:
        raise ValueError("native exchange generator differs from checked-out source")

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


def diagnostic_cli(arguments: list[str]) -> int:
    if len(arguments) != 2:
        raise ValueError("usage: --native-diagnostic EXCHANGE_DIR REPORT_PATH")
    exchange, output = (Path(argument).resolve() for argument in arguments)
    if output.is_relative_to(exchange):
        raise ValueError("diagnostic report must not modify the native exchange")
    status = 0
    try:
        report = build_report(exchange)
        if report["status"] != "complete":
            status = 1
    except (ArithmeticError, KeyError, OSError, ValueError, csv.Error) as error:
        report = {
            "schema": "meth-enrichment-decimal-diagnostic-v1",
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
            (exchange / "native-tail-convergence.tsv").unlink()
            error_output = Path(directory) / "error.json"
            self.assertEqual(diagnostic_cli([str(exchange), str(error_output)]), 1)
            self.assertIn('"acceptance": false', error_output.read_text(encoding="utf-8"))
            self.assertIn('"status": "error"', error_output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--native-diagnostic"]:
        raise SystemExit(diagnostic_cli(sys.argv[2:]))
    unittest.main()
