"""Invented paired RMA measurements and source-receiving boundaries only."""

import contextlib
import copy
import csv
import gzip
import io
import json
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import venomics_vit_results as subject


def fixture():
    records = []
    for group, people in (
        ("priorVIT", range(1, 12)),
        ("after12monthsVIT", range(1, 13)),
        ("control", range(13, 25)),
        ("after1MonthVIT", range(25, 37)),
        ("beekeeper", range(37, 49)),
    ):
        for person in people:
            records.append(
                {
                    "accession": f"invented-{len(records) + 1}",
                    "title": f"{group}_{person}",
                    "organism": "Homo sapiens",
                    "platform": "GPL22841",
                    "characteristics": {"individual id": str(person)},
                }
            )
    names = [row["accession"] for row in records]
    design, _ = subject.paired_design(records)
    features = []
    for key, differences in (
        ("1_at", [0] * 11),
        ("2_at", [2] * 11),
        ("3_at", [-2] * 11),
        ("4_at", [-1] * 10 + [20]),
    ):
        values = [Decimal(5)] * 59
        for row in design:
            if row["cell"] == "after":
                values[names.index(row["accession"])] += Decimal(
                    differences[int(row["participant"]) - 1]
                )
        features.append(subject.Feature(key, tuple(values)))
    return records, names, features, design


def rational_oracle(values):
    ordered = sorted(Fraction(value) for value in values)
    mean = sum(ordered) / 11
    loo = [(sum(ordered) - value) / 10 for value in ordered]
    return {
        "mean": float(mean),
        "median": float(ordered[5]),
        "minimum": float(ordered[0]),
        "maximum": float(ordered[-1]),
        "range": float(ordered[-1] - ordered[0]),
        "loo_mean_minimum": float(min(loo)),
        "loo_mean_maximum": float(max(loo)),
        "loo_max_absolute_shift": float(max(abs(value - mean) for value in loo)),
    }


class NumericalQualification(unittest.TestCase):
    def test_complete_family_rational_oracle_and_private_boundary(self):
        _, names, features, design = fixture()
        rows, private, summary = subject.analyze_matrix(
            names, features, design, include_private=True
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual(len(private), 44)
        self.assertEqual(summary["deposited_features"], 4)
        self.assertEqual(summary["eligible_features"], 4)
        self.assertEqual(summary["excluded_features"], 0)
        self.assertEqual(
            summary["mean_direction_counts"], {"negative": 1, "zero": 1, "positive": 2}
        )
        for row, values in zip(
            rows, ([0] * 11, [2] * 11, [-2] * 11, [-1] * 10 + [20]), strict=True
        ):
            for key, expected in rational_oracle(values).items():
                self.assertLessEqual(abs(row[key] - expected), 1e-12)
            self.assertEqual(
                row["positive_people"] + row["zero_people"] + row["negative_people"], 11
            )
            self.assertNotIn("participant", row)
        self.assertEqual(rows[-1]["median"], -1)
        self.assertEqual(rows[-1]["range"], 21)
        self.assertEqual(rows[-1]["loo_mean_minimum"], -1)
        self.assertTrue(rows[-1]["loo_sign_reversal"])
        self.assertFalse(rows[-1]["loo_sign_stable"])
        self.assertEqual(subject.analyze_matrix(names, features, design)[1], [])

    def test_column_person_offset_and_inventory_invariances(self):
        _, names, features, design = fixture()
        expected = subject.analyze_matrix(names, features, design)
        order = list(reversed(range(59)))
        permuted = [replace(f, values=tuple(f.values[i] for i in order)) for f in features]
        renamed = [{**row, "participant": str(100 - int(row["participant"]))} for row in design]
        actual = subject.analyze_matrix(
            [names[i] for i in order], permuted, list(reversed(renamed))
        )
        self.assertEqual(actual, expected)
        altered = []
        paired_accessions = {row["accession"] for row in design}
        for feature in features:
            values = list(feature.values)
            for row in design:
                values[names.index(row["accession"])] += Decimal(row["participant"]) / 4
            for i, name in enumerate(names):
                if name not in paired_accessions:
                    values[i] = Decimal(-1000 + i)
            altered.append(replace(feature, values=tuple(values)))
        self.assertEqual(subject.analyze_matrix(names, altered, design), expected)

    def test_visit_reversal_and_zero_tolerance(self):
        _, names, features, design = fixture()
        ordinary = subject.analyze_matrix(names, features, design)[0]
        reversed_design = [
            {**row, "cell": "after" if row["cell"] == "prior" else "prior"} for row in design
        ]
        reverse = subject.analyze_matrix(names, features, reversed_design)[0]
        for first, second in zip(ordinary, reverse, strict=True):
            self.assertEqual(first["mean"], -second["mean"])
            self.assertEqual(first["median"], -second["median"])
            self.assertEqual(first["range"], second["range"])
            self.assertEqual(first["positive_people"], second["negative_people"])
            self.assertEqual(first["loo_mean_minimum"], -second["loo_mean_maximum"])
            self.assertEqual(first["loo_sign_reversal"], second["loo_sign_reversal"])
        self.assertEqual(subject.sign(1e-12), "zero")
        self.assertEqual(subject.sign(-1e-12), "zero")
        self.assertEqual(subject.sign(1.0001e-12), "positive")
        self.assertEqual(subject.sign(-1.0001e-12), "negative")
        for bad in ([0] * 10, [0] * 10 + [math.inf], [0] * 10 + [math.nan]):
            with self.assertRaises(ValueError):
                subject.summarize(bad)

    def test_inventory_identity_pairing_and_counts(self):
        records, _, _, _ = fixture()
        design, inventory = subject.paired_design(records)
        self.assertEqual(len(design), 22)
        self.assertEqual(inventory["inventory_only_arrays"], 37)
        cases = [records[:-1], records[:-1] + records[:1]]
        for field, value in (
            ("title", "wrong"),
            ("organism", "Mus musculus"),
            ("platform", "GPL0"),
        ):
            altered = copy.deepcopy(records)
            altered[0][field] = value
            cases.append(altered)
        altered = copy.deepcopy(records)
        altered[0]["characteristics"]["individual id"] = "999"
        cases.append(altered)
        altered = copy.deepcopy(records)
        altered[1]["title"] = altered[0]["title"]
        altered[1]["characteristics"] = altered[0]["characteristics"]
        cases.append(altered)
        altered = copy.deepcopy(records)
        altered[0]["title"] = "priorVIT_99"
        altered[0]["characteristics"]["individual id"] = "99"
        cases.append(altered)
        altered = copy.deepcopy(records)
        altered[-1]["title"] = "control_48"
        cases.append(altered)
        for candidate in cases:
            with self.subTest(candidate=candidate[0]), self.assertRaises(ValueError):
                subject.paired_design(candidate)

    def test_invalid_axes_values_and_feature_keys_fail_closed(self):
        _, names, features, design = fixture()
        cases = [
            (names[:-1], features, design),
            (names[:-1] + names[:1], features, design),
            (names, [], design),
            (names, features, design[:-1]),
            (names, features, design[:-1] + design[:1]),
            (names, features, [{**row, "cell": "prior"} for row in design]),
            (names, features, [{**row, "accession": "absent"} for row in design]),
            (names, features + features[:1], design),
            (names, [replace(features[0], key="")], design),
            (names, [replace(features[0], values=features[0].values[:-1])], design),
        ]
        for value in ("NaN", "Infinity", "-Infinity"):
            cases.append((names, [subject.Feature("1_at", (Decimal(value),) * 59)], design))
        for arguments in cases:
            with self.subTest(case=len(arguments[1])), self.assertRaises(ValueError):
                subject.analyze_matrix(*arguments)


class ReceivingQualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.records, self.names, self.features, self.design = fixture()
        (self.root / "GSE92866").mkdir()
        self.pins = {}
        for name in subject.SOURCE_PINS:
            raw = ("invented fixture source " + name).encode()
            (self.root / name).write_bytes(raw)
            self.pins[name] = (len(raw), subject.digest(raw))
        self.protocol = self.root / "protocol.json"
        self.protocol_data = {
            "accession": "GSE92866",
            "decision": "benchmark_only",
            "source": {
                "pins": [
                    {"relative_path": name, "bytes": size, "sha256": sha}
                    for name, (size, sha) in self.pins.items()
                ]
            },
        }
        self.write_protocol()
        received = subject.qualifier()
        self.helper = SimpleNamespace(
            samples=lambda path: self.records,
            matrix=received.matrix,
            summary=received.summary,
        )

    def write_protocol(self):
        self.protocol.write_text(json.dumps(self.protocol_data), encoding="utf-8")
        self.protocol_hash = subject.digest(self.protocol.read_bytes())

    def run_fixture(self, public, private=None):
        with (
            patch.object(subject, "SOURCE_PINS", self.pins),
            patch.object(subject, "qualifier", return_value=self.helper),
            patch.object(subject, "read_matrix", return_value=(self.names, self.features)),
        ):
            return subject.run(self.root, self.protocol, self.protocol_hash, public, private)

    def test_export_aggregates_private_permissions_no_overwrite(self):
        output, private = self.root / "public", self.root / "private"
        receipt = self.run_fixture(output, private)
        self.assertEqual(receipt["results"]["eligible_features"], 4)
        self.assertEqual(receipt["paired_design"]["rank"], 12)
        self.assertEqual(receipt["paired_design"]["residual_df"], 10)
        self.assertEqual(receipt["private_object"]["rows"], 44)
        self.assertFalse(receipt["population_inference"])
        self.assertFalse(receipt["clinical_efficacy_estimate"])
        self.assertEqual(private.stat().st_mode & 0o777, 0o700)
        self.assertEqual((private / "person-differences.csv").stat().st_mode & 0o777, 0o600)
        for item in receipt["public_objects"]:
            raw = (output / item["file"]).read_bytes()
            self.assertEqual(len(raw), item["bytes"])
            self.assertEqual(subject.digest(raw), item["sha256"])
        with (output / "feature-response.csv").open() as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 4)
        self.assertNotIn("participant", rows[0])
        self.assertEqual((output / "excluded-features.csv").read_text(), "feature_key,reason\n")
        with self.assertRaises(FileExistsError):
            self.run_fixture(output)
        receipt = self.run_fixture(self.root / "public-only")
        self.assertIsNone(receipt["private_object"])

    def test_source_protocol_scope_and_private_checkout_boundaries(self):
        with self.assertRaisesRegex(ValueError, "protocol hash"):
            subject.run(self.root, self.protocol, "0" * 64, self.root / "bad")
        for key, value in (("accession", "other"), ("decision", "inference")):
            original = self.protocol_data[key]
            self.protocol_data[key] = value
            self.write_protocol()
            with self.assertRaisesRegex(ValueError, "scope"):
                self.run_fixture(self.root / "bad")
            self.protocol_data[key] = original
        self.write_protocol()
        with self.assertRaisesRegex(ValueError, "outside checkout"):
            self.run_fixture(self.root / "bad", subject.ROOT / "private-invented")
        first = next(iter(self.pins))
        (self.root / first).write_bytes(b"mutated source")
        with self.assertRaisesRegex(ValueError, "pinned original"):
            self.run_fixture(self.root / "bad")
        self.protocol_data["source"]["pins"] = []
        self.write_protocol()
        with self.assertRaisesRegex(ValueError, "source family"):
            self.run_fixture(self.root / "bad")
        self.assertFalse((self.root / "bad").exists())

    def test_metadata_matrix_and_rank_disagreement(self):
        self.names[-1] = "invented-different-assay"
        with self.assertRaisesRegex(ValueError, "metadata axis"):
            self.run_fixture(self.root / "bad")
        self.names[-1] = self.records[-1]["accession"]
        original = self.helper.summary
        self.helper.summary = lambda *args: {
            "rows": 22,
            "columns": 12,
            "rank": 11,
            "residual_df": 11,
            "contrasts_estimable": {"after_minus_prior": False},
        }
        with self.assertRaisesRegex(ValueError, "design changed"):
            self.run_fixture(self.root / "bad")
        self.helper.summary = original

    def write_matrix(self, header, rows):
        buffer = io.StringIO()
        buffer.write("!series_matrix_table_begin\n")
        writer = csv.writer(buffer, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        buffer.write("!series_matrix_table_end\n")
        (self.root / "GSE92866/GSE92866_series_matrix.txt.gz").write_bytes(
            gzip.compress(buffer.getvalue().encode())
        )

    def test_complete_matrix_parser_and_malformed_families(self):
        header = ["ID_REF", *self.names]
        values = ["5.125"] * 59
        self.write_matrix(header, ([f"{i}_at", *values] for i in range(1, 18488)))
        names, features = subject.read_matrix(self.root)
        self.assertEqual(names, self.names)
        self.assertEqual(len(features), 18487)
        self.assertEqual(features[0].values[0], Decimal("5.125"))
        cases = [
            (["wrong", *self.names], [["1_at", *values]]),
            (["ID_REF", *self.names[:-1], self.names[0]], [["1_at", *values]]),
            (header, [["1_at", *values[:-1]]]),
            (header, [["unmapped", *values]]),
            (header, [["1_at", *values], ["1_at", *values]]),
            (header, [["1_at", "NaN", *values[1:]]]),
            (header, [["1_at", *values]]),
        ]
        for candidate_header, rows in cases:
            self.write_matrix(candidate_header, rows)
            with self.assertRaises(ValueError):
                subject.read_matrix(self.root)

    def test_qualifier_helper_pins_and_cli_paths(self):
        self.assertTrue(callable(subject.qualifier().samples))
        for name in ("QUALIFIER_SHA256", "RANK_SHA256"):
            with patch.object(subject, name, "0" * 64), self.assertRaises(ValueError):
                subject.qualifier()
        with (
            patch.object(subject.importlib.util, "spec_from_file_location", return_value=None),
            self.assertRaises(ValueError),
        ):
            subject.qualifier()
        argv = [
            "venomics_vit_results.py",
            "--source-root",
            str(self.root),
            "--protocol",
            str(self.protocol),
            "--frozen-protocol-sha256",
            self.protocol_hash,
            "--public-output",
            str(self.root / "cli"),
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(subject, "run", return_value={"results": {"invented": True}}),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(subject.main(), 0)
        with (
            patch.object(sys, "argv", argv),
            patch.object(subject, "run", side_effect=ValueError("invented failure")),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(subject.main(), 2)


if __name__ == "__main__":
    unittest.main()
