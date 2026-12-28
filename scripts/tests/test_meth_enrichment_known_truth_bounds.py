#!/usr/bin/env python3
"""Invented controls for EN07 numerical attribution; these are not native observations."""

# SPDX-FileCopyrightText: Rare Venomics contributors
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import copy
import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import meth_enrichment_known_truth_bounds as bounds
from meth_enrichment_known_truth_batches import DYNAMIC_HEADERS, PLAN_HEADER, SETS, encode_tsv

PLAN = [
    ("z-case", "invented", "1", "1", "threshold", "1"),
    ("a-case", "invented", "1", "1", "threshold", "2"),
]


def fmt(value: float) -> str:
    return format(value, ".17e")


def request_fields(request: bounds.Request) -> tuple[str, ...]:
    return (
        str(request.red),
        str(request.white),
        str(request.draws),
        fmt(request.fractional),
        str(request.reported),
        fmt(request.odds),
        bounds.bits(request.odds),
    )


def fixture() -> bounds.Tables:
    """Use distinct native/sorted orders and binary-exact copied values."""
    native: list[tuple[str, ...]] = []
    rust: list[tuple[str, ...]] = []
    side: list[tuple[str, ...]] = []
    for case in (row[0] for row in PLAN):
        for term in SETS:
            red = 64 if term in ("high", "low") else 16
            request = bounds.Request(red, 128 - red, 1, 1.0, 1, 1.0)
            p, q = red / 128, 0.25 if red == 16 else 0.5
            native.append((case, term, str(red), "1", "1", "1", "1", repr(p), repr(q), "computed"))
            rust.append((case, term, fmt(q), fmt(p), fmt(q), "concordant", "computed"))
            side.append(
                (
                    case,
                    term,
                    *request_fields(request),
                    *request_fields(request),
                    fmt(p),
                    fmt(q),
                    fmt(p),
                    fmt(q),
                    fmt(p),
                    fmt(q),
                    "concordant",
                    "computed",
                    "computed",
                    "computed",
                    "computed",
                )
            )
    order = {term: index for index, term in enumerate(SETS)}
    rust.sort(key=lambda row: (row[0], order[row[1]]))
    side.sort(key=lambda row: (row[0], order[row[1]]))
    return {
        "planned.tsv": encode_tsv(PLAN_HEADER, PLAN),
        "planned-results.tsv": encode_tsv(
            ("case_id", "set_id"), ((row[0], term) for row in PLAN for term in SETS)
        ),
        "case-status.tsv": encode_tsv(
            DYNAMIC_HEADERS["case-status.tsv"],
            ((row[0], "1", "computed", "none") for row in PLAN),
        ),
        "native-results.tsv": encode_tsv(DYNAMIC_HEADERS["native-results.tsv"], native),
        "rust-known-truth-results.tsv": encode_tsv(bounds.RUST_COLUMNS, rust),
        bounds.SIDECAR: encode_tsv(bounds.SIDE_COLUMNS, side),
    }


def change(files: bounds.Tables, name: str, column: str, value: str, *, index: int = 0) -> None:
    lines = files[name].decode().splitlines()
    header = lines[0].split("\t")
    rows = [line.split("\t") for line in lines[1:]]
    rows[index][header.index(column)] = value
    files[name] = encode_tsv(header, rows)


def analytic_family() -> list[bounds.Observation]:
    # One draw gives p = odds / (odds + 3), independently of the DP.
    # Two 1/193, four 1/4 and five 1/2 tails yield BH:
    # 11/386, 11/24 and 1/2 respectively.
    odds = [1 / 64] * 2 + [1.0] * 4 + [3.0] * 5
    probabilities = [Fraction(1, 193)] * 2 + [Fraction(1, 4)] * 4 + [Fraction(1, 2)] * 5
    adjusted = [Fraction(11, 386)] * 2 + [Fraction(11, 24)] * 4 + [Fraction(1, 2)] * 5
    rows: list[bounds.Observation] = []
    for term, weight, exact_p, exact_q in zip(SETS, odds, probabilities, adjusted, strict=True):
        request = bounds.Request(1, 3, 1, 1.0, 1, weight)
        p, q = float(exact_p), float(exact_q)
        side = (
            "analytic",
            term,
            *request_fields(request),
            *request_fields(request),
            fmt(p),
            fmt(q),
            fmt(p),
            fmt(q),
            fmt(p),
            fmt(q),
            "concordant",
            "computed",
            "computed",
            "computed",
            "computed",
        )
        rows.append(
            bounds.Observation(
                "analytic",
                term,
                request,
                request,
                p,
                q,
                p,
                q,
                p,
                q,
                "computed",
                side,
                repr(p),
                repr(q),
            )
        )
    return rows


class ReceivingTests(unittest.TestCase):
    def test_fixed_denominator_and_separate_native_rust_orders(self) -> None:
        plan = bounds.frozen_plan()
        self.assertEqual(len(plan), 3072)
        self.assertEqual(len(plan) * len(SETS), 33792)
        self.assertNotEqual([row[0] for row in plan], sorted(row[0] for row in plan))
        rows = bounds.receive_tables(fixture(), PLAN)
        self.assertEqual(
            [(row.case_id, row.set_id) for row in rows],
            [(case[0], term) for case in PLAN for term in SETS],
        )
        self.assertEqual(len(rows), 22)

    def test_missing_duplicate_extra_and_reordered_rows_are_rejected(self) -> None:
        for name in ("native-results.tsv", "rust-known-truth-results.tsv", bounds.SIDECAR):
            original = fixture()
            lines = original[name].splitlines(keepends=True)
            mutations = (
                lines[:-1],
                [*lines[:2], *lines[1:]],
                [*lines[:2], lines[1], *lines[3:]],
                [lines[0], lines[2], lines[1], *lines[3:]],
            )
            for mutated in mutations:
                with self.subTest(name=name, rows=len(mutated)):
                    files = copy.copy(original)
                    files[name] = b"".join(mutated)
                    with self.assertRaises(ValueError):
                        bounds.receive_tables(files, PLAN)

    def test_exact_copied_bits_and_request_bits_are_required(self) -> None:
        cases = (
            (bounds.SIDECAR, "native_odds_bits", "3ff0000000000001"),
            (bounds.SIDECAR, "native_odds", fmt(math.nextafter(1.0, math.inf))),
            (bounds.SIDECAR, "native_raw_p", fmt(math.nextafter(0.125, math.inf))),
            (bounds.SIDECAR, "native_raw_fdr", fmt(math.nextafter(0.25, math.inf))),
            (bounds.SIDECAR, "rust_request_p", fmt(math.nextafter(0.125, math.inf))),
            (bounds.SIDECAR, "rust_request_fdr", fmt(math.nextafter(0.25, math.inf))),
            (bounds.SIDECAR, "rust_fractional_de", "0.5"),
            ("native-results.tsv", "DE", "0"),
        )
        for name, column, value in cases:
            with self.subTest(column=column):
                files = fixture()
                change(files, name, column, value)
                with self.assertRaises(ValueError):
                    bounds.receive_tables(files, PLAN)

    def test_nonfinite_partial_and_status_mismatches_are_rejected(self) -> None:
        cases = (
            ("native-results.tsv", "raw_p", "nan"),
            (bounds.SIDECAR, "native_request_p", "inf"),
            (bounds.SIDECAR, "rust_request_p", "NA"),
            (bounds.SIDECAR, "rust_odds", "NA"),
            (bounds.SIDECAR, "native_request_status", "not_computed"),
            (bounds.SIDECAR, "receiver_status", "native_unavailable"),
            (bounds.SIDECAR, "rust_draws", "02"),
        )
        for name, column, value in cases:
            with self.subTest(column=column):
                files = fixture()
                change(files, name, column, value)
                with self.assertRaises(ValueError):
                    bounds.receive_tables(files, PLAN)

    def test_raw_above_one_is_only_accepted_for_original_zero_de(self) -> None:
        files = fixture()
        for name, field in (
            ("native-results.tsv", "raw_p"),
            (bounds.SIDECAR, "native_raw_p"),
        ):
            change(files, name, field, repr(math.nextafter(1.0, math.inf)))
        with self.assertRaises(ValueError):
            bounds.receive_tables(files, PLAN)
        self.assertGreater(bounds.checked_probability("1.0000000000000004", raw_zero=True), 1)
        with self.assertRaises(ValueError):
            bounds.checked_probability("1.000000000002", raw_zero=True)
        with self.assertRaises(ValueError):
            bounds.checked_probability("-0.01", raw_zero=True)

    def test_unavailable_case_retains_every_native_and_rust_set_row(self) -> None:
        files = fixture()
        # Native first case is z-case; Rust first case is a-case.
        change(files, "case-status.tsv", "status", "budget_not_run")
        for index in range(11):
            change(files, "native-results.tsv", "status", "budget_not_run", index=index)
            for column in ("fractional_DE", "DE", "draws", "odds", "raw_p", "raw_fdr"):
                change(files, "native-results.tsv", column, "NA", index=index)
            sorted_index = index + 11
            for column in bounds.SIDE_COLUMNS[2:22]:
                change(files, bounds.SIDECAR, column, "NA", index=sorted_index)
            for column, value in (
                ("receiver_status", "native_unavailable"),
                ("rust_request_status", "not_computed"),
                ("native_request_status", "not_computed"),
                ("rust_request_fdr_status", "error:incomplete_family"),
                ("native_request_fdr_status", "error:incomplete_family"),
            ):
                change(files, bounds.SIDECAR, column, value, index=sorted_index)
            for column, value in (
                ("native_receiver_fdr", "NA"),
                ("diagnostic_p", "NA"),
                ("diagnostic_fdr", "NA"),
                ("receiver_status", "native_unavailable"),
                ("diagnostic_status", "not_computed"),
            ):
                change(files, "rust-known-truth-results.tsv", column, value, index=sorted_index)
        rows = bounds.receive_tables(files, PLAN)
        self.assertEqual(len(rows), 22)
        self.assertTrue(all(row.native is None and row.rust is None for row in rows[:11]))
        self.assertTrue(all(row.status == "budget_not_run" for row in rows[:11]))

    def test_fdr_unavailability_does_not_relabel_a_computed_raw_tail(self) -> None:
        files = fixture()
        for column, value in (
            ("rust_request_fdr", "NA"),
            ("rust_request_fdr_status", "error:incomplete_family"),
        ):
            change(files, bounds.SIDECAR, column, value)
        for column, value in (
            ("diagnostic_fdr", "NA"),
            ("diagnostic_status", "computed_p_incomplete_family"),
        ):
            change(files, "rust-known-truth-results.tsv", column, value)
        rows = bounds.receive_tables(files, PLAN)
        affected = [row for row in rows if row.case_id == "a-case" and row.set_id == SETS[0]][0]
        self.assertEqual(affected.rust_p, 0.125)
        self.assertIsNone(affected.rust_q)


class MathematicalTests(unittest.TestCase):
    def test_independent_one_draw_rationals_and_nontrivial_complete_bh(self) -> None:
        rows = analytic_family()
        result, report = bounds.evaluate(rows)
        self.assertTrue(report["fixture_mathematical_comparison_passed"])
        self.assertEqual(report["compared_cases"], 1)
        self.assertEqual(report["compared_set_outcomes"], 11)
        self.assertEqual(report["classifications"]["concordant"], 11)
        self.assertEqual(report["unique_complete_requests"], 3)
        for row, output in zip(rows, result, strict=True):
            request = row.native
            assert request is not None
            exact_p = Fraction.from_float(request.odds) / (Fraction.from_float(request.odds) + 3)
            values = dict(zip((*bounds.SIDE_COLUMNS, *bounds.EXTRA_COLUMNS), output, strict=True))
            self.assertLessEqual(Fraction(Decimal(values["native_p_lower"])), exact_p)
            self.assertGreaterEqual(Fraction(Decimal(values["native_p_upper"])), exact_p)
        first = dict(zip((*bounds.SIDE_COLUMNS, *bounds.EXTRA_COLUMNS), result[0], strict=True))
        self.assertLessEqual(Fraction(Decimal(first["native_q_lower"])), Fraction(11, 386))
        self.assertGreaterEqual(Fraction(Decimal(first["native_q_upper"])), Fraction(11, 386))
        middle = dict(zip((*bounds.SIDE_COLUMNS, *bounds.EXTRA_COLUMNS), result[2], strict=True))
        self.assertLessEqual(Fraction(Decimal(middle["native_q_lower"])), Fraction(11, 24))
        self.assertGreaterEqual(Fraction(Decimal(middle["native_q_upper"])), Fraction(11, 24))

    def test_independent_candidate_error_is_not_hidden_by_native_agreement(self) -> None:
        rows = analytic_family()
        rows[0] = replace(rows[0], native_request_p=0.2)
        _, report = bounds.evaluate(rows)
        self.assertFalse(report["fixture_mathematical_comparison_passed"])
        self.assertEqual(report["classifications"]["candidate_error"], 1)
        self.assertEqual(report["legacy_mismatch_terms"], 0)

    def test_native_approximation_and_legacy_components_are_separate(self) -> None:
        rows = analytic_family()
        rows[0] = replace(rows[0], native_p=0.02, native_q=0.2)
        _, report = bounds.evaluate(rows)
        self.assertTrue(report["fixture_mathematical_comparison_passed"])
        self.assertEqual(report["classifications"]["native_approximation"], 1)
        self.assertEqual(report["legacy_mismatch_terms"], 1)
        self.assertEqual(report["legacy_p_mismatches"], 1)
        self.assertEqual(report["legacy_fdr_mismatches"], 1)
        self.assertEqual(report["legacy_decision_mismatches"], 1)

    def test_exact_binary64_threshold_and_spanning_interval(self) -> None:
        threshold = Decimal.from_float(0.05)
        lower = Decimal.from_float(math.nextafter(0.05, 0.0))
        upper = Decimal.from_float(math.nextafter(0.05, math.inf))
        self.assertEqual(
            bounds.comparison(0.05, 0.05, (threshold, threshold), (threshold, threshold)),
            (True, True, True),
        )
        self.assertIsNone(bounds.comparison(0.05, 0.05, (threshold, threshold), (lower, upper))[2])
        self.assertFalse(
            bounds.comparison(
                0.05, math.nextafter(0.05, math.inf), (threshold, threshold), (threshold, threshold)
            )[2]
        )

    def test_tolerance_enclosure_straddles_remain_unresolved(self) -> None:
        context = bounds.directed_context(bounds.ROUND_FLOOR)
        point = Decimal.from_float(0.5)
        boundary = context.subtract(point, bounds.NATIVE_TOLERANCE)
        epsilon = Decimal("1e-70")
        lower, upper = context.subtract(boundary, epsilon), context.add(boundary, epsilon)
        self.assertFalse(bounds.interval_comparison(0.5, (lower, upper))[0])
        verdict, error = bounds.interval_verdict(0.5, (lower, upper))
        self.assertIsNone(verdict)
        self.assertEqual(error, bounds.interval_comparison(0.5, (lower, upper))[1])
        self.assertTrue(bounds.interval_verdict(0.5, (boundary, boundary))[0])
        inside = context.add(boundary, context.multiply(Decimal(2), epsilon))
        outside = context.subtract(boundary, context.multiply(Decimal(2), epsilon))
        self.assertTrue(bounds.interval_verdict(0.5, (inside, inside))[0])
        self.assertFalse(bounds.interval_verdict(0.5, (outside, outside))[0])
        # Exceeding the absolute allowance alone does not prove disagreement.
        relative_inside = Decimal("1.9999999999985")
        self.assertTrue(bounds.interval_verdict(2.0, (relative_inside, relative_inside))[0])
        relative_outside = Decimal("1.999999999997")
        self.assertFalse(bounds.interval_verdict(2.0, (relative_outside, relative_outside))[0])
        row = analytic_family()[-1]
        family = [
            replace(row, set_id=term, sidecar=(row.case_id, term, *row.sidecar[2:]))
            for term in SETS
        ]
        with patch.object(bounds, "interval_tail", return_value=(lower, upper)):
            result, report = bounds.evaluate(family)
        self.assertFalse(report["fixture_mathematical_comparison_passed"])
        self.assertEqual(report["classifications"]["unresolved"], 11)
        self.assertEqual(report["classifications"]["candidate_error"], 0)
        self.assertEqual(report["native_request_p_unresolved"], 11)
        self.assertEqual(report["native_request_q_unresolved"], 11)
        reason_index = len(bounds.SIDE_COLUMNS) + bounds.EXTRA_COLUMNS.index("reason")
        self.assertTrue(all(row[reason_index] == "interval_comparison_ambiguous" for row in result))

    def test_width_includes_bh_and_errors_keep_their_comparison_surface(self) -> None:
        rows = analytic_family()
        result, report = bounds.evaluate(rows)
        self.assertEqual(report["total_request_observations"], 22)
        self.assertEqual(report["unique_complete_requests"], 3)
        self.assertEqual(report["memoized_request_reuses"], 19)
        p_widths: list[Decimal] = []
        q_widths: list[Decimal] = []
        context = bounds.directed_context(bounds.ROUND_CEILING)
        for output in result:
            values = dict(zip((*bounds.SIDE_COLUMNS, *bounds.EXTRA_COLUMNS), output, strict=True))
            for prefix in ("native", "rust"):
                p_widths.append(
                    context.subtract(
                        Decimal(values[prefix + "_p_upper"]), Decimal(values[prefix + "_p_lower"])
                    )
                )
                q_widths.append(
                    context.subtract(
                        Decimal(values[prefix + "_q_upper"]), Decimal(values[prefix + "_q_lower"])
                    )
                )
        self.assertGreater(max(q_widths), max(p_widths))
        self.assertEqual(Decimal(report["maximum_interval_width"]), max(p_widths + q_widths))
        for label in bounds.SURFACES:
            for field in ("p", "fdr"):
                error = Decimal(report["maximum_outward_absolute_errors"][label][field])
                self.assertGreater(error, 0)
                self.assertLess(error, bounds.NATIVE_TOLERANCE)
        rows[0] = replace(rows[0], native_request_p=0.2)
        _, failed = bounds.evaluate(rows)
        actual_bound = Fraction(
            Decimal(failed["maximum_outward_absolute_errors"]["native_request"]["p"])
        )
        exact_error = Fraction.from_float(0.2) - Fraction(1, 193)
        self.assertGreaterEqual(actual_bound, exact_error)
        self.assertLess(actual_bound - exact_error, Fraction(1, 10**60))
        self.assertLess(
            Decimal(failed["maximum_outward_absolute_errors"]["rust_request"]["p"]),
            bounds.NATIVE_TOLERANCE,
        )

    def test_attribution_and_nontransitive_tolerance(self) -> None:
        good = (True, True, True)
        bad = (False, True, True)
        for native, candidate, derived, cross, legacy, expected in (
            (good, good, good, good, (False, False, False), "concordant"),
            (bad, good, good, good, (True, False, False), "native_approximation"),
            (good, good, good, bad, (True, False, False), "parameter_rounding"),
            (bad, good, good, bad, (True, False, False), "both"),
            (good, bad, good, good, (False, False, False), "candidate_error"),
            (good, good, bad, good, (False, False, False), "candidate_error"),
            (good, good, good, (True, True, None), (False, False, False), "unresolved"),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(
                    bounds.classification(native, candidate, derived, cross, legacy), expected
                )
        centre = (Decimal("0.5"), Decimal("0.5"))
        first, second = 0.5 - 0.75e-12, 0.5 + 0.75e-12
        self.assertTrue(bounds.interval_comparison(first, centre)[0])
        self.assertTrue(bounds.interval_comparison(second, centre)[0])
        self.assertFalse(bounds.near(first, second))
        self.assertEqual(
            bounds.classification(good, good, good, good, (True, False, False)),
            "both_within_tolerance_nontransitive_difference",
        )

    def test_partial_family_keeps_all_rows_and_blocks_bh_qualification(self) -> None:
        rows = analytic_family()
        rows[0] = replace(rows[0], native_request_p=None, native_request_q=None)
        result, report = bounds.evaluate(rows)
        self.assertEqual(len(result), 11)
        self.assertFalse(report["fixture_mathematical_comparison_passed"])
        self.assertEqual(report["compared_cases"], 0)
        self.assertEqual(report["classifications"]["unavailable"], 11)
        self.assertEqual(report["legacy_comparable_terms"], 11)
        with self.assertRaises(ValueError):
            bounds.family_bounds([(Decimal(0), Decimal(0))] * 10)

    def test_interval_failure_and_width_failure_retain_all_rows(self) -> None:
        for answer in (ArithmeticError("injected"), (Decimal("0.1"), Decimal("0.2"))):
            with self.subTest(answer=answer):
                if isinstance(answer, Exception):
                    target = patch.object(bounds, "interval_tail", side_effect=answer)
                else:
                    target = patch.object(bounds, "interval_tail", return_value=answer)
                with target:
                    result, report = bounds.evaluate(analytic_family())
                self.assertEqual(len(result), 11)
                self.assertFalse(report["fixture_mathematical_comparison_passed"])
                self.assertEqual(report["classifications"]["unresolved"], 11)

    def test_budget_preflight_runs_before_any_interval_evaluation(self) -> None:
        for limit in ("MAX_FAMILY_STATES", "MAX_STATES"):
            with self.subTest(limit=limit), patch.object(bounds, limit, 0):
                with patch.object(bounds, "interval_tail") as compute:
                    with self.assertRaises(ValueError):
                        bounds.evaluate(analytic_family())
                    compute.assert_not_called()
        request = bounds.Request(2000, 1, 1001, 1.0, 1, 1.0)
        row = replace(analytic_family()[0], native=request, rust=request)
        with self.assertRaises(ValueError):
            bounds.preflight([row])

    def test_complete_request_cache_preserves_exact_odds_and_fractional_bits(self) -> None:
        row = analytic_family()[0]
        request = row.native
        assert request is not None
        copies = [
            replace(row, set_id=term, sidecar=(row.case_id, term, *row.sidecar[2:]))
            for term in SETS
        ]
        original = bounds.interval_tail
        with patch.object(bounds, "interval_tail", wraps=original) as compute:
            _, report = bounds.evaluate(copies)
        self.assertEqual(compute.call_count, 1)
        self.assertEqual(report["compared_set_outcomes"], 11)
        base = replace(request, red=2, white=2)
        row = replace(row, native=base, rust=base)
        changed_odds = replace(base, odds=math.nextafter(base.odds, math.inf))
        changed_fraction = replace(base, fractional=math.nextafter(1.0, math.inf))
        requests, _ = bounds.preflight(
            [
                row,
                replace(row, rust=changed_odds),
                replace(row, rust=changed_fraction),
            ]
        )
        self.assertEqual(len(requests), 3)


class OutputTests(unittest.TestCase):
    def test_error_summary_and_full_planned_error_ledger_are_retained(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            exchange, output = directory / "exchange", directory / "output"
            exchange.mkdir()
            with patch.object(bounds, "snapshot", side_effect=ValueError("invented missing input")):
                with redirect_stdout(io.StringIO()) as printed:
                    status = bounds.main([str(exchange), str(output)])
            self.assertEqual(status, 1)
            raw = (output / "summary.json").read_bytes()
            self.assertLessEqual(len(raw), 32768)
            summary = json.loads(raw)
            self.assertEqual(summary["schema"], "meth-enrichment-known-truth-bounds-v1")
            self.assertEqual(summary["status"], "error")
            self.assertFalse(summary["fixture_mathematical_comparison_passed"])
            self.assertEqual(summary["compared_set_outcomes"], 0)
            self.assertEqual(summary["comparison_file"]["rows"], 33792)
            self.assertEqual(summary["planned_cases"], 3072)
            self.assertEqual(summary["planned_set_outcomes"], 33792)
            self.assertEqual(printed.getvalue(), raw.decode())
            for key in (
                *bounds.HOLDS,
                "method_acceptance",
                "replacement_qualification",
                "publication",
            ):
                self.assertFalse(summary[key])

    def test_report_cannot_modify_exchange_or_overwrite_prior_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            exchange = directory / "exchange"
            exchange.mkdir()
            with self.assertRaises(ValueError):
                bounds.main([str(exchange), str(exchange / "report")])
            output = directory / "output"
            output.mkdir()
            with self.assertRaises(FileExistsError):
                bounds.main([str(exchange), str(output)])

    def test_output_size_limit_fails_before_unbounded_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "comparison.tsv"
            with patch.object(bounds, "COMPARISON_BYTES", 1):
                with self.assertRaises(ValueError):
                    bounds.write_comparisons(path, bounds.failed_rows(PLAN, "invented"))


if __name__ == "__main__":
    unittest.main()
