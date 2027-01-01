"""Invented private exchanges specify the diagnostics adapter before implementation.

Frozen API:
    spearman(left, right) -> {status, reason, terms, available_pairs, rho}
    write_diagnostics(exchanges, output, *, identity, expected) -> private record

The caller supplies exactly primary/sensitivity exchange directories, the existing
five source/run identity fields, and per-family generator/universe/foreground
SHA-256 identities, authoritative tested/selected counts, and byte/hash pins for
the seven FILES below. Counts come from the already-validated input contract and
receipt; the adapter has no hardcoded cohort counts. Pins are collected only after
the existing same-job exchange validation. The adapter validates the consumed
native manifest entries, permits other native exports in that manifest, and
records every consumed file identity. It does not replace upstream scientific,
input, runtime or native-exchange qualification.

Ranks compare native received values with the independent Rust recurrence, using
average ranks for exact ties. No incomplete recurrence family may be ranked on a
subset. Cross-family intersections are descriptive and preserve each source q;
they neither recompute BH nor establish a new acceptance threshold. Every output
is private, aggregate and non-admitting. The consumer's exchange directories are
output/primary/exchange and output/sensitivity/exchange. The new diagnostics.json
is directly under their common output root, with no overwrite or symlink traversal.

All fixtures are invented. These tests execute only in GitHub Actions.
"""

import contextlib
import copy
import hashlib
import io
import json
import math
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kabuki_enrichment_diagnostics as diagnostics

FILES = (
    "metadata.tsv",
    "set-index.tsv",
    "set-intermediates.tsv",
    "sha256sums.txt",
    "rust-tail-diagnostics.tsv",
    "rust-recurrence-family.tsv",
    "summary.json",
)
INDEX = ["collection", "set_id", "source_genes", "eligible_genes", "disposition"]
INTERMEDIATES = [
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
]
TAILS = [
    "collection",
    "set_id",
    "native_raw_p",
    "native_received_p",
    "recurrence_p",
    "precise_native_p",
    "native_fallback",
    "recurrence_status",
]
RECURRENCE = ["collection", "set_id", "recurrence_fdr", "status"]
DECISIONS = ("scientific_admission", "replacement", "production_adoption", "publication")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": digest(raw)}


def private_write(path, raw):
    path.write_bytes(raw)
    path.chmod(0o600)


def encode_tsv(header, rows):
    return ("\n".join("\t".join(map(str, row)) for row in [header, *rows]) + "\n").encode()


def term(set_id, p, q):
    return {"set_id": set_id, "p": p, "q": q, "rust_p": p, "rust_q": q}


def invented_rows():
    return {
        "primary": {
            "GO": [
                term("GO:0000001", 0.01, 0.02),
                term("GO:0000002", 0.01, 0.02),
                term("GO:0000003", 0.04, 4 * 0.04 / 3),
                term("GO:0000004", 0.8, 0.8),
                term("GO:0000005", None, None),
            ],
            "Reactome": [
                term("R-HSA-10001", 0.2, 0.6),
                term("R-HSA-10002", 0.4, 0.6),
                term("R-HSA-10003", 0.8, 0.8),
                term("R-HSA-10004", None, None),
            ],
        },
        "sensitivity": {
            "GO": [
                term("GO:0000001", 0.01, 0.04),
                term("GO:0000002", 0.02, 0.04),
                term("GO:0000003", 0.06, 0.06),
                term("GO:0000004", None, None),
                term("GO:0000005", 0.03, 0.04),
            ],
            "Reactome": [
                term("R-HSA-10001", 0.1, 0.3),
                term("R-HSA-10002", 0.3, 0.45),
                term("R-HSA-10003", None, None),
                term("R-HSA-10004", 0.5, 0.5),
            ],
        },
    }


class SpearmanControls(unittest.TestCase):
    def test_exact_ties_use_average_ranks(self):
        result = diagnostics.spearman([0.1, 0.1, 0.4, 0.8], [0.4, 0.2, 0.2, 0.8])
        self.assertEqual(
            result,
            {"status": "computed", "reason": None, "terms": 4, "available_pairs": 4, "rho": 0.5},
        )

    def test_monotone_reversed_and_jointly_permuted_vectors(self):
        left, right = [0.1, 0.1, 0.4, 0.8], [0.4, 0.2, 0.2, 0.8]
        self.assertEqual(diagnostics.spearman(left, left)["rho"], 1.0)
        self.assertEqual(diagnostics.spearman([1, 2, 3], [3, 2, 1])["rho"], -1.0)
        order = [2, 0, 3, 1]
        self.assertEqual(
            diagnostics.spearman([left[i] for i in order], [right[i] for i in order])["rho"],
            0.5,
        )

    def test_numerical_tolerance_does_not_merge_distinct_ranks(self):
        adjacent = math.nextafter(0.01, math.inf)
        self.assertEqual(
            diagnostics.spearman([0.01, adjacent, 0.8], [adjacent, 0.01, 0.8])["rho"],
            0.5,
        )

    def test_large_integer_values_keep_exact_order_and_ties(self):
        for base in (2**53, -(2**53) - 4):
            with self.subTest(base=base):
                result = diagnostics.spearman(
                    [base, base + 1, base + 2], [base + 1, base, base + 2]
                )
                self.assertEqual(result["status"], "computed")
                self.assertEqual(result["rho"], 0.5)
        base = 2**53
        self.assertEqual(
            diagnostics.spearman(
                [base, float(base), base + 1, base + 2],
                [base + 1, base, float(base), base + 2],
            )["rho"],
            0.5,
        )

    def test_undefined_and_incomplete_are_explicit(self):
        for left, right, status, reason, pairs in (
            ([], [], "undefined", "fewer_than_two_pairs", 0),
            ([0.2], [0.3], "undefined", "fewer_than_two_pairs", 1),
            ([0.2, 0.2], [0.1, 0.3], "undefined", "constant_vector", 2),
            ([0.1, 0.3], [0.2, 0.2], "undefined", "constant_vector", 2),
            ([0.1, None, 0.3], [0.1, 0.2, 0.3], "unavailable", "incomplete_pairs", 2),
        ):
            with self.subTest(left=left, right=right):
                self.assertEqual(
                    diagnostics.spearman(left, right),
                    {
                        "status": status,
                        "reason": reason,
                        "terms": len(left),
                        "available_pairs": pairs,
                        "rho": None,
                    },
                )

    def test_invalid_vector_shape_type_and_nonfinite_values_fail(self):
        for left, right in (
            ([1], [1, 2]),
            ([True, 0.2], [0.1, 0.2]),
            (["0.1", 0.2], [0.1, 0.2]),
            ([math.nan, 0.2], [0.1, 0.2]),
            ([0.1, 0.2], [math.inf, 0.2]),
            ([0.1, 0.2], [-math.inf, 0.2]),
        ):
            with self.subTest(left=left, right=right), self.assertRaises(ValueError):
                diagnostics.spearman(left, right)


class PrivateExchangeDiagnostics(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name).resolve()
        self.private.chmod(0o700)
        self.exchanges = {
            family: self.private / family / "exchange" for family in ("primary", "sensitivity")
        }
        for path in self.exchanges.values():
            path.parent.mkdir(mode=0o700)
            path.mkdir(mode=0o700)
        self.output = self.private / "diagnostics.json"
        self.identity = {
            "source_revision": "a" * 40,
            "source_tree": "b" * 40,
            "run_id": "123",
            "run_attempt": "1",
            "contract_sha256": "c" * 64,
        }
        self.expected = {
            family: {
                "generator_sha256": digest(b"invented native exporter"),
                "universe_sha256": digest(f"invented {family} universe".encode()),
                "foreground_sha256": digest(f"invented {family} foreground".encode()),
                "tested": 12 if family == "primary" else 16,
                "selected": 2 if family == "primary" else 3,
                "files": {},
            }
            for family in self.exchanges
        }
        self.rows = invented_rows()
        self.emit()

    def emit(self):
        for family, folder in self.exchanges.items():
            metadata = {
                "schema": "kabuki-enrichment-exchange-v1",
                "input_family": family,
                "platform": "450K",
                "build": "hg19",
                "annotation_release": "IlluminaHumanMethylation450kanno.ilmn12.hg19@0.6.1",
                "reactome_sha256": digest(b"invented Reactome source"),
                "reference_origin": "current_pinned_native",
                "original_source_qualified": "not_applicable",
                "native_family_received": "true",
                "scientific_admission": "false",
                "runtime_R": "4.5.0",
                "runtime_platform": "x86_64-pc-linux-gnu",
                "tested_probes": self.expected[family]["tested"],
                "selected_probes": self.expected[family]["selected"],
                **{
                    key: self.expected[family][key]
                    for key in ("generator_sha256", "universe_sha256", "foreground_sha256")
                },
            }
            private_write(folder / "metadata.tsv", encode_tsv(["key", "value"], metadata.items()))
            indices, intermediates, tails, recurrence = [], [], [], []
            tested_sets = errors = decision_changes = tail_mismatches = bh_mismatches = 0
            for collection, rows in self.rows[family].items():
                complete = all(row["rust_p"] is not None for row in rows if row["p"] is not None)
                for row in rows:
                    set_id, p, q = row["set_id"], row["p"], row["q"]
                    if p is None:
                        disposition = "no_gene_in_tested_universe"
                        indices.append([collection, set_id, 3, 0, disposition])
                        intermediates.append(
                            [collection, set_id, disposition, 0, "NA", "NA", 2, *(["NA"] * 7)]
                        )
                        continue
                    indices.append([collection, set_id, 3, 2, "tested"])
                    intermediates.append(
                        [collection, set_id, "tested", 2, 1, 1, 2, 0.2, 0.1, 2, p, p, q, q]
                    )
                    tested_sets += 1
                    missing = row["rust_p"] is None
                    errors += int(missing)
                    if not missing:
                        tail_mismatches += int(
                            not math.isclose(p, row["rust_p"], abs_tol=1e-12, rel_tol=1e-12)
                        )
                    tails.append(
                        [
                            collection,
                            set_id,
                            p,
                            p,
                            "NA" if missing else row["rust_p"],
                            p,
                            "false",
                            "WorkLimit" if missing else "computed",
                        ]
                    )
                    recurrence.append(
                        [
                            collection,
                            set_id,
                            row["rust_q"] if complete else "NA",
                            "computed" if complete else "error:incomplete_family",
                        ]
                    )
                    if complete:
                        decision_changes += int((q <= 0.05) != (row["rust_q"] <= 0.05))
                        bh_mismatches += int(
                            not math.isclose(q, row["rust_q"], abs_tol=1e-12, rel_tol=1e-12)
                        )
            private_write(folder / "set-index.tsv", encode_tsv(INDEX, indices))
            private_write(
                folder / "set-intermediates.tsv", encode_tsv(INTERMEDIATES, intermediates)
            )
            private_write(folder / "rust-tail-diagnostics.tsv", encode_tsv(TAILS, tails))
            private_write(folder / "rust-recurrence-family.tsv", encode_tsv(RECURRENCE, recurrence))
            summary = {
                "schema": "kabuki-enrichment-comparison-summary-v1",
                "input_family": family,
                "native_mapping_pwf_family_receiver": "passed",
                "qualified_fixture": f"Kabuki_{family}",
                "numeric_comparisons": 100,
                "maximum_absolute_error": 0.0,
                "tested_sets": tested_sets,
                "empty_sets_retained": len(indices) - tested_sets,
                "diagnostic_terms": tested_sets,
                "diagnostic_errors": errors,
                "native_tail_mismatches": tail_mismatches,
                "precise_tail_mismatches": tail_mismatches,
                "diagnostic_bh_mismatches": bh_mismatches,
                "diagnostic_decision_changes": decision_changes,
                "native_exact_zero_fallbacks": 0,
                "native_urn_cases": 1100,
                "native_urn_mismatches": 1,
                "native_urn_errors": 0,
                "diagnostic_native_tail_parity": False,
                "standalone_native_replacement_qualified": False,
                "scientific_admission": False,
            }
            private_write(folder / "summary.json", (json.dumps(summary) + "\n").encode())
            self.repin(family)

    def repin(self, family):
        folder = self.exchanges[family]
        manifest = "".join(f"{pin(folder / name)['sha256']}  {name}\n" for name in FILES[:3])
        private_write(folder / "sha256sums.txt", manifest.encode())
        self.expected[family]["files"] = {name: pin(folder / name) for name in FILES}

    def change_tsv(self, family, name, transform):
        path = self.exchanges[family] / name
        rows = [line.split("\t") for line in path.read_text().splitlines()]
        transform(rows)
        private_write(path, encode_tsv(rows[0], rows[1:]))
        self.repin(family)

    def execute(self):
        return diagnostics.write_diagnostics(
            self.exchanges, self.output, identity=self.identity, expected=self.expected
        )

    def assert_rejected(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(ValueError):
                self.execute()
        self.assertFalse(self.output.exists())
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")

    def test_complete_exchange_is_private_source_bound_and_non_admitting(self):
        before = {
            str(path): path.read_bytes()
            for folder in self.exchanges.values()
            for path in folder.iterdir()
        }
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            record = self.execute()
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(record, json.loads(self.output.read_text()))
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
        self.assertEqual(
            set(record),
            {
                "schema",
                "identity",
                "sources",
                "comparison",
                "families",
                "primary_vs_sensitivity",
                *DECISIONS,
            },
        )
        self.assertEqual(record["schema"], "kabuki-enrichment-diagnostics-v1")
        self.assertEqual(record["identity"], self.identity)
        self.assertEqual(record["sources"], self.expected)
        self.assertEqual(
            record["comparison"],
            {
                "ranking": "spearman",
                "tie_rule": "average_exact",
                "bh_threshold": 0.05,
                "bh_inclusive": True,
            },
        )
        self.assertTrue(all(record[key] is False for key in DECISIONS))
        self.assertEqual(set(record["families"]), {"primary", "sensitivity"})
        for family, collections in record["families"].items():
            self.assertEqual(set(collections), {"GO", "Reactome"})
            for collection, value in collections.items():
                self.assertEqual(value["tested_sets"], 4 if collection == "GO" else 3)
                self.assertEqual(value["untested_sets"], 1)
                paired = value["native_received_vs_rust_recurrence"]
                self.assertEqual(paired["p"]["rho"], 1.0, family)
                self.assertEqual(paired["q"]["rho"], 1.0, family)
        encoded = self.output.read_text()
        for collections in self.rows.values():
            for rows in collections.values():
                for row in rows:
                    self.assertNotIn(row["set_id"], encoded)
        self.assertEqual(before, {path: Path(path).read_bytes() for path in before})

    def test_cross_family_comparison_joins_identity_and_keeps_original_full_family_q(self):
        self.rows["sensitivity"]["GO"].reverse()
        self.emit()
        result = self.execute()["primary_vs_sensitivity"]["GO"]
        self.assertEqual(
            result["eligibility"],
            {
                "source_shared": 5,
                "source_primary_only": 0,
                "source_sensitivity_only": 0,
                "tested_both": 3,
                "primary_tested_only": 1,
                "sensitivity_tested_only": 1,
                "neither_tested": 0,
            },
        )
        significance = result["native_received"]["significance"]
        self.assertEqual(significance["terms"], 3)
        self.assertEqual(
            [significance[key] for key in ("both", "left_only", "right_only", "neither")],
            [2, 0, 0, 1],
        )
        # On the common three terms, recomputing BH would turn primary term 3
        # from q=4*0.04/3 into q=0.04 and change the last count above.
        self.assertEqual(result["native_received"]["q"]["rho"], 1.0)

    def test_rank_differences_use_actual_rust_p_and_q_in_each_collection(self):
        probabilities, adjusted = [0.4, 0.2, 0.2, 0.8], [4 * 0.4 / 3, 0.4, 0.4, 0.8]
        for row, p, q in zip(self.rows["primary"]["GO"][:4], probabilities, adjusted, strict=True):
            row.update(rust_p=p, rust_q=q)
        self.emit()
        result = self.execute()["families"]["primary"]
        go = result["GO"]["native_received_vs_rust_recurrence"]
        self.assertEqual(go["p"]["rho"], 0.5)
        self.assertEqual(go["q"]["rho"], 0.5)
        self.assertEqual(go["significance"]["left_only"], 2)
        self.assertEqual(result["Reactome"]["native_received_vs_rust_recurrence"]["p"]["rho"], 1.0)

    def test_constant_and_singleton_collections_retain_undefined_rank_outcomes(self):
        for row in self.rows["primary"]["Reactome"]:
            if row["p"] is not None:
                row.update(p=0.2, q=0.2, rust_p=0.2, rust_q=0.2)
        self.rows["sensitivity"]["Reactome"] = [term("R-HSA-10001", 0.1, 0.1)]
        self.emit()
        record = self.execute()
        for family, reason in (
            ("primary", "constant_vector"),
            ("sensitivity", "fewer_than_two_pairs"),
        ):
            paired = record["families"][family]["Reactome"]["native_received_vs_rust_recurrence"]
            for field in ("p", "q"):
                self.assertEqual(paired[field]["status"], "undefined")
                self.assertEqual(paired[field]["reason"], reason)
                self.assertIsNone(paired[field]["rho"])

    def test_unmatched_source_ids_and_untested_terms_remain_visible(self):
        self.rows["sensitivity"]["GO"][-1]["set_id"] = "GO:0000006"
        self.rows["sensitivity"]["GO"].append(term("GO:0000007", None, None))
        self.emit()
        eligibility = self.execute()["primary_vs_sensitivity"]["GO"]["eligibility"]
        self.assertEqual(eligibility["source_shared"], 4)
        self.assertEqual(eligibility["source_primary_only"], 1)
        self.assertEqual(eligibility["source_sensitivity_only"], 2)
        self.assertEqual(eligibility["neither_tested"], 2)

    def test_significance_boundary_is_inclusive_without_numeric_tolerance(self):
        row = self.rows["primary"]["GO"][2]
        row.update(
            p=0.0375,
            q=0.05,
            rust_p=math.nextafter(0.0375, math.inf),
            rust_q=math.nextafter(0.05, math.inf),
        )
        self.emit()
        value = self.execute()["families"]["primary"]["GO"]["native_received_vs_rust_recurrence"]
        self.assertEqual(value["significance"]["left_only"], 1)
        self.assertEqual(value["significance"]["right_only"], 0)

    def test_incomplete_recurrence_holds_entire_collection_and_cross_family_subset(self):
        # This failed term is outside the cross-family tested intersection.
        self.rows["primary"]["GO"][3]["rust_p"] = None
        self.emit()
        record = self.execute()
        family = record["families"]["primary"]["GO"]["native_received_vs_rust_recurrence"]
        for field in ("p", "q", "significance"):
            self.assertEqual(family[field]["status"], "unavailable")
            self.assertEqual(family[field]["reason"], "incomplete_family")
            self.assertEqual(family[field]["terms"], 4)
        cross = record["primary_vs_sensitivity"]["GO"]
        self.assertEqual(cross["native_received"]["p"]["status"], "computed")
        for field in ("p", "q", "significance"):
            self.assertEqual(cross["rust_recurrence"][field]["status"], "unavailable")
            self.assertEqual(cross["rust_recurrence"][field]["terms"], 3)
        other = record["families"]["primary"]["Reactome"]["native_received_vs_rust_recurrence"]
        self.assertEqual(other["p"]["status"], "computed")
        self.assertIsNone(family["q"]["rho"])
        self.assertIsNone(family["significance"]["both"])

    def test_no_common_tested_terms_is_undefined_without_removing_source_sets(self):
        for row in self.rows["sensitivity"]["GO"]:
            if row["p"] is not None:
                row["set_id"] = row["set_id"].replace("000000", "000010")
        self.emit()
        result = self.execute()["primary_vs_sensitivity"]["GO"]
        self.assertEqual(result["eligibility"]["tested_both"], 0)
        self.assertEqual(result["native_received"]["p"]["status"], "undefined")
        self.assertEqual(result["native_received"]["p"]["terms"], 0)

    def test_same_set_spelling_in_different_collections_does_not_join_collections(self):
        for family in self.rows.values():
            family["Reactome"][0]["set_id"] = "GO:0000001"
        self.emit()
        result = self.execute()["primary_vs_sensitivity"]
        self.assertEqual(result["GO"]["eligibility"]["tested_both"], 3)
        self.assertEqual(result["Reactome"]["eligibility"]["tested_both"], 2)

    def test_missing_duplicate_unknown_and_reordered_rows_fail_closed(self):
        for name, mutation in (
            ("set-index.tsv", lambda rows: rows.append(rows[1].copy())),
            ("set-intermediates.tsv", lambda rows: rows.pop()),
            ("rust-tail-diagnostics.tsv", lambda rows: rows.append(rows[1].copy())),
            ("rust-recurrence-family.tsv", lambda rows: rows[1].__setitem__(1, "unknown")),
            ("set-intermediates.tsv", lambda rows: rows.__setitem__(slice(1, 3), rows[2:0:-1])),
            ("set-index.tsv", lambda rows: rows[1].__setitem__(0, "Other")),
            ("set-index.tsv", lambda rows: rows[1].__setitem__(1, "")),
            ("set-index.tsv", lambda rows: rows[1].__setitem__(1, "bad\x00identifier")),
            ("set-index.tsv", lambda rows: rows[1].__setitem__(1, "bad identifier")),
            ("set-index.tsv", lambda rows: rows[1].__setitem__(1, "x" * 257)),
        ):
            with self.subTest(name=name, mutation=mutation):
                self.emit()
                self.change_tsv("primary", name, mutation)
                self.assert_rejected()

    def test_headers_ragged_lines_and_duplicate_metadata_are_rejected(self):
        for name, mutation in (
            ("metadata.tsv", lambda rows: rows.append(rows[1].copy())),
            ("set-index.tsv", lambda rows: rows[0].__setitem__(1, "identifier")),
            ("set-intermediates.tsv", lambda rows: rows[1].append("extra")),
            ("rust-tail-diagnostics.tsv", lambda rows: rows[1].pop()),
        ):
            with self.subTest(name=name):
                self.emit()
                self.change_tsv("primary", name, mutation)
                self.assert_rejected()

    def test_nonfinite_and_out_of_range_p_and_q_are_rejected(self):
        for name, column in (
            ("set-intermediates.tsv", 11),
            ("set-intermediates.tsv", 13),
            ("rust-tail-diagnostics.tsv", 3),
            ("rust-tail-diagnostics.tsv", 4),
            ("rust-recurrence-family.tsv", 2),
        ):
            for value in ("NaN", "inf", "-inf", "-0.001", "1.0001", "NA"):
                with self.subTest(name=name, column=column, value=value):
                    self.emit()
                    self.change_tsv(
                        "primary",
                        name,
                        lambda rows, col=column, changed=value: rows[1].__setitem__(col, changed),
                    )
                    self.assert_rejected()

    def test_preserved_native_raw_overshoot_is_not_confused_with_received_probability(self):
        probabilities, adjusted = [1, 1, 0.04, 0.8], [1, 1, 0.16, 1]
        for row, p, q in zip(self.rows["primary"]["GO"][:4], probabilities, adjusted, strict=True):
            row.update(p=p, q=q, rust_p=p, rust_q=q)
        self.emit()
        self.change_tsv(
            "primary",
            "set-intermediates.tsv",
            lambda rows: rows[1].__setitem__(slice(4, 6), ["0", "0"]),
        )
        self.change_tsv(
            "primary",
            "set-intermediates.tsv",
            lambda rows: rows[2].__setitem__(slice(4, 6), ["0", "0"]),
        )
        self.change_tsv(
            "primary",
            "set-intermediates.tsv",
            lambda rows: rows[1].__setitem__(10, "1.0000000000005"),
        )
        self.change_tsv(
            "primary",
            "rust-tail-diagnostics.tsv",
            lambda rows: rows[1].__setitem__(2, "1.0000000000005"),
        )
        value = self.execute()["families"]["primary"]["GO"]["native_received_vs_rust_recurrence"]
        # The first two received values tie exactly at one. Ranking preserved
        # raw values instead would break that tie and change the correlation.
        self.assertEqual(value["p"]["rho"], 1.0)

    def test_explicit_failure_cannot_carry_a_manufactured_p_or_partial_bh(self):
        self.change_tsv(
            "primary", "rust-tail-diagnostics.tsv", lambda rows: rows[1].__setitem__(7, "WorkLimit")
        )
        self.assert_rejected()
        self.rows["primary"]["GO"][0]["rust_p"] = None
        self.emit()
        self.change_tsv(
            "primary", "rust-recurrence-family.tsv", lambda rows: rows[2].__setitem__(2, "0.02")
        )
        self.assert_rejected()

    def test_untested_native_term_cannot_carry_a_probability(self):
        self.change_tsv(
            "primary", "set-intermediates.tsv", lambda rows: rows[5].__setitem__(11, "1")
        )
        self.assert_rejected()

    def test_metadata_family_reference_and_input_identity_changes_are_rejected(self):
        for key, value in (
            ("input_family", "sensitivity"),
            ("schema", "meth-enrichment-exchange-v1"),
            ("generator_sha256", "0" * 64),
            ("universe_sha256", "0" * 64),
            ("foreground_sha256", "0" * 64),
            ("native_family_received", "false"),
            ("reference_origin", "historical"),
            ("original_source_qualified", "true"),
            ("scientific_admission", "true"),
            ("tested_probes", "13"),
            ("selected_probes", "3"),
            ("build", "hg38"),
            ("platform", "EPIC"),
        ):
            with self.subTest(key=key):
                self.emit()
                self.change_tsv(
                    "primary",
                    "metadata.tsv",
                    lambda rows, field=key, changed=value: next(
                        row for row in rows[1:] if row[0] == field
                    ).__setitem__(1, changed),
                )
                self.assert_rejected()

    def test_family_counts_are_supplied_by_the_validated_caller(self):
        self.expected["primary"].update(tested=21, selected=4)
        self.expected["sensitivity"].update(tested=25, selected=5)
        self.emit()
        record = self.execute()
        self.assertEqual(record["sources"]["primary"]["tested"], 21)
        self.assertEqual(record["sources"]["sensitivity"]["selected"], 5)

    def test_invalid_authoritative_count_types_and_relations_are_rejected(self):
        original = copy.deepcopy(self.expected)
        for tested, selected in ((True, 2), (12, False), (0, 0), (12, 13), (12, -1)):
            with self.subTest(tested=tested, selected=selected):
                self.expected = copy.deepcopy(original)
                self.expected["primary"].update(tested=tested, selected=selected)
                self.assert_rejected()

    def test_cross_family_reference_identity_drift_is_rejected(self):
        self.change_tsv(
            "sensitivity",
            "metadata.tsv",
            lambda rows: next(row for row in rows[1:] if row[0] == "reactome_sha256").__setitem__(
                1, "0" * 64
            ),
        )
        self.assert_rejected()

    def test_summary_identity_counts_and_admission_are_required(self):
        for key, value in (
            ("input_family", "sensitivity"),
            ("native_mapping_pwf_family_receiver", "failed"),
            ("tested_sets", 1),
            ("empty_sets_retained", 0),
            ("diagnostic_terms", 1),
            ("diagnostic_errors", 1),
            ("scientific_admission", True),
            ("standalone_native_replacement_qualified", True),
        ):
            with self.subTest(key=key):
                self.emit()
                path = self.exchanges["primary"] / "summary.json"
                value_record = json.loads(path.read_text())
                value_record[key] = value
                private_write(path, json.dumps(value_record).encode())
                self.repin("primary")
                self.assert_rejected()

    def test_duplicate_json_keys_are_not_silently_collapsed(self):
        path = self.exchanges["primary"] / "summary.json"
        raw = path.read_text().replace('"tested_sets": 7', '"tested_sets": 7, "tested_sets": 7')
        private_write(path, raw.encode())
        self.repin("primary")
        self.assert_rejected()

    def test_file_bytes_hashes_and_native_manifest_are_all_checked(self):
        for name in FILES:
            with self.subTest(name=name):
                self.emit()
                path = self.exchanges["primary"] / name
                private_write(path, path.read_bytes() + b"\n")
                self.assert_rejected()
        self.emit()
        self.expected["primary"]["files"]["set-index.tsv"]["sha256"] = "0" * 64
        self.assert_rejected()
        self.emit()
        path = self.exchanges["primary"] / "sha256sums.txt"
        private_write(path, path.read_bytes().replace(b"  set-index.tsv", b"  ../set-index.tsv"))
        self.expected["primary"]["files"]["sha256sums.txt"] = pin(path)
        self.assert_rejected()

    def test_manifest_duplicate_missing_and_wrong_native_hash_are_rejected(self):
        for change in (
            lambda rows: rows + [rows[0]],
            lambda rows: rows[1:],
            lambda rows: ["0" * 64 + rows[0][64:], *rows[1:]],
        ):
            with self.subTest(change=change):
                self.emit()
                path = self.exchanges["primary"] / "sha256sums.txt"
                private_write(
                    path, ("\n".join(change(path.read_text().splitlines())) + "\n").encode()
                )
                self.expected["primary"]["files"]["sha256sums.txt"] = pin(path)
                self.assert_rejected()

    def test_native_manifest_may_include_additional_unconsumed_exports(self):
        folder = self.exchanges["primary"]
        extra = folder / "gene-universe.tsv"
        private_write(extra, b"invented additional native export; diagnostics do not consume it\n")
        manifest = folder / "sha256sums.txt"
        private_write(
            manifest,
            manifest.read_bytes() + f"{pin(extra)['sha256']}  {extra.name}\n".encode(),
        )
        self.expected["primary"]["files"]["sha256sums.txt"] = pin(manifest)
        record = self.execute()
        self.assertEqual(record["sources"]["primary"]["files"], self.expected["primary"]["files"])
        self.assertNotIn(extra.name, record["sources"]["primary"]["files"])

    def test_identity_shape_and_missing_extra_pin_records_are_rejected(self):
        original = copy.deepcopy(self.identity)
        for key, value in (
            ("source_tree", "x" * 40),
            ("run_attempt", "0"),
            ("source_revision", True),
            ("contract_sha256", "a" * 40),
            ("unexpected", "value"),
        ):
            with self.subTest(key=key):
                self.identity = {**original, key: value}
                self.assert_rejected()
        self.identity = original
        del self.expected["primary"]["files"]["set-index.tsv"]
        self.assert_rejected()
        self.emit()
        self.expected["primary"]["files"]["unexpected.tsv"] = {"bytes": 1, "sha256": "d" * 64}
        self.assert_rejected()

    def test_both_named_distinct_exchange_folders_are_required(self):
        original = self.exchanges.copy()
        for exchanges in (
            {"primary": original["primary"]},
            {**original, "other": original["primary"]},
            {"primary": original["primary"], "sensitivity": original["primary"]},
        ):
            with self.subTest(exchanges=exchanges):
                self.exchanges = exchanges
                self.assert_rejected()
        self.exchanges = original

    def test_whole_file_line_row_total_and_output_limits_are_enforced(self):
        for name, limit in (
            ("MAX_FILE_BYTES", 16),
            ("MAX_LINE_BYTES", 16),
            ("MAX_ROWS", 2),
            ("MAX_TOTAL_BYTES", 16),
            ("MAX_OUTPUT_BYTES", 16),
        ):
            with self.subTest(name=name), patch.object(diagnostics, name, limit):
                self.assert_rejected()

    def test_existing_output_is_preserved(self):
        private_write(self.output, b"preserve original private evidence\n")
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(self.output.read_bytes(), b"preserve original private evidence\n")

    @unittest.skipUnless(os.name == "posix", "private filesystem semantics require POSIX")
    def test_output_symlink_even_when_dangling_is_refused(self):
        target = self.private / "absent-target.json"
        self.output.symlink_to(target)
        with self.assertRaises(ValueError):
            self.execute()
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(target.exists())

    @unittest.skipUnless(os.name == "posix", "private filesystem semantics require POSIX")
    def test_input_symlinks_and_nonprivate_input_files_are_refused(self):
        path = self.exchanges["primary"] / "set-index.tsv"
        target = self.private / "copied-index.tsv"
        private_write(target, path.read_bytes())
        path.unlink()
        path.symlink_to(target)
        self.assert_rejected()
        path.unlink()
        private_write(path, target.read_bytes())
        path.chmod(0o644)
        self.assert_rejected()

    @unittest.skipUnless(os.name == "posix", "private filesystem semantics require POSIX")
    def test_input_directory_symlink_is_refused(self):
        path = self.exchanges["primary"]
        target = self.private / "moved-primary"
        path.rename(target)
        path.symlink_to(target, target_is_directory=True)
        self.assert_rejected()

    @unittest.skipUnless(os.name == "posix", "private filesystem semantics require POSIX")
    def test_output_parent_symlink_is_refused(self):
        link = self.private / "linked-parent"
        link.symlink_to(self.private, target_is_directory=True)
        self.output = link / "diagnostics.json"
        self.assert_rejected()

    def test_output_cannot_be_written_inside_an_input_exchange(self):
        self.output = self.exchanges["primary"] / "diagnostics.json"
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
