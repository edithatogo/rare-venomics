"""Invented four-donor inputs and independent decimal arithmetic only."""

import contextlib
import csv
import gzip
import io
import json
import math
import sys
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal, localcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import venomics_t06_results as subject


def fixture():
    names, design, values = [], [], []
    for donor in range(4):
        for cell in ("control_4", "low_4", "high_4", "control_24", "low_24", "high_24"):
            title = f"invented-{donor}-{cell}"
            names.append(title)
            design.append({"title": title, "donor": f"invented-{donor}", "cell": cell})
            offset = {
                "control_4": 0,
                "low_4": 1,
                "high_4": 2,
                "control_24": 1,
                "low_24": 2,
                "high_24": 3,
            }[cell]
            values.append(Decimal(2) ** (Decimal(2 + offset) + Decimal(donor) / 4) - 1)
    features = [
        subject.Feature("original-1", "shared-symbol", tuple(values)),
        subject.Feature(
            "original-2", "shared-symbol", tuple(Decimal(1000000) - value for value in values)
        ),
        subject.Feature("zero", "zero", (Decimal(0),) * 24),
    ]
    return names, features, design


def decimal_oracle(names, features, design):
    with localcontext() as context:
        context.prec = 70
        totals = [sum((feature.values[i] for feature in features), Decimal(0)) for i in range(24)]
        index = {(row["donor"], row["cell"]): names.index(row["title"]) for row in design}
        result = {}
        for feature in features:
            if (
                sum(
                    value * 1000000 >= total
                    for value, total in zip(feature.values, totals, strict=True)
                )
                < 4
            ):
                continue
            z = [
                ((Decimal(1) + value * 1000000 / total).ln() / Decimal(2).ln())
                for value, total in zip(feature.values, totals, strict=True)
            ]
            for contrast in subject.CONTRASTS:
                control = "control_" + contrast.rsplit("_", 1)[1]
                delta = [
                    z[index[(donor, contrast)]] - z[index[(donor, control)]]
                    for donor in sorted({row["donor"] for row in design})
                ]
                result[(feature.key, contrast)] = float(sum(delta) / 4)
        return result


class NumericalQualification(unittest.TestCase):
    def test_high_precision_oracle_and_complete_family(self):
        names, features, design = fixture()
        rows, excluded, private, summary = subject.analyze_matrix(
            names, features, design, include_private=True
        )
        expected = decimal_oracle(names, features, design)
        self.assertEqual(len(rows), 8)
        self.assertEqual(len(private), 32)
        self.assertEqual([row["feature_key"] for row in excluded], ["zero"])
        self.assertEqual(summary["eligible_features"], 2)
        for row in rows:
            self.assertLess(
                abs(row["mean"] - expected[(row["feature_key"], row["contrast"])]), 1e-12
            )
            self.assertEqual(
                row["positive_donors"] + row["zero_donors"] + row["negative_donors"], 4
            )
        for contrast, value in (("low_4", 1.0), ("high_4", 2.0), ("low_24", 1.0), ("high_24", 2.0)):
            self.assertAlmostEqual(
                next(
                    row["mean"]
                    for row in rows
                    if row["feature_key"] == "original-1" and row["contrast"] == contrast
                ),
                value,
                places=12,
            )
        self.assertTrue(all(row["loo_sign_stable"] for row in rows))
        self.assertEqual(len({row["feature_key"] for row in rows}), 2)

    def test_axis_donor_rename_and_column_scale_invariance(self):
        names, features, design = fixture()
        original = subject.analyze_matrix(names, features, design)
        order = list(reversed(range(24)))
        transformed = [
            replace(feature, values=tuple(feature.values[i] * Decimal(i + 1) for i in order))
            for feature in features
        ]
        altered = subject.analyze_matrix(
            [names[i] for i in order],
            transformed,
            [{**row, "donor": "renamed-" + row["donor"]} for row in reversed(design)],
        )
        for first, second in zip(original[0], altered[0], strict=True):
            self.assertEqual(first, second)
        self.assertEqual(original[1], altered[1])
        self.assertEqual(original[2], [])

    def test_zero_reference_and_heterogeneity_loo(self):
        null = subject.summarize([0.0] * 4)
        self.assertEqual(null["mean"], 0)
        self.assertEqual(null["zero_donors"], 4)
        self.assertTrue(null["loo_sign_stable"])
        discordant = subject.summarize([-1.0, -1.0, -1.0, 6.0])
        self.assertEqual(discordant["mean"], 0.75)
        self.assertEqual(discordant["median"], -1)
        self.assertEqual(discordant["range"], 7)
        self.assertEqual(discordant["loo_mean_minimum"], -1)
        self.assertAlmostEqual(discordant["loo_mean_maximum"], 4 / 3)
        self.assertTrue(discordant["loo_sign_reversal"])
        self.assertFalse(discordant["loo_sign_stable"])
        self.assertEqual(subject.sign(1e-12), "zero")
        self.assertEqual(subject.sign(-1.0001e-12), "negative")
        for bad in ([1.0] * 3, [1.0, 2.0, 3.0, math.inf]):
            with self.assertRaises(ValueError):
                subject.summarize(bad)

    def test_exact_expression_boundary_and_common_filter(self):
        names, _, design = fixture()
        keep = (Decimal(1),) * 4 + (Decimal(0),) * 20
        drop = (Decimal(1),) * 3 + (Decimal("0.9999999999999999999"),) + (Decimal(0),) * 20
        features = [
            subject.Feature("boundary", "a", keep),
            subject.Feature("below", "b", drop),
            subject.Feature(
                "rest",
                "c",
                tuple(Decimal(1000000) - a - b for a, b in zip(keep, drop, strict=True)),
            ),
        ]
        rows, excluded, _, summary = subject.analyze_matrix(names, features, design)
        self.assertEqual({row["feature_key"] for row in rows}, {"boundary", "rest"})
        self.assertEqual(excluded[0]["passing_assays"], 3)
        self.assertEqual(summary["excluded_features"], 1)
        self.assertEqual(
            {row["contrast"] for row in rows if row["feature_key"] == "boundary"},
            set(subject.CONTRASTS),
        )

    def test_empty_eligible_family_is_explicit(self):
        names, _, design = fixture()
        features = [
            subject.Feature(
                str(i), str(i), tuple(Decimal(1000000) if i == j else Decimal(0) for j in range(24))
            )
            for i in range(24)
        ]
        rows, excluded, _, summary = subject.analyze_matrix(names, features, design)
        self.assertEqual(rows, [])
        self.assertEqual(len(excluded), 24)
        self.assertTrue(
            all(row["median_absolute_mean"] is None for row in summary["contrasts"].values())
        )
        self.assertTrue(all(row["empty_family_reason"] for row in summary["contrasts"].values()))

    def test_malformed_axes_values_and_duplicate_features_rejected(self):
        names, features, design = fixture()
        cases = [
            (names[:-1], features, design),
            (names[:-1] + names[:1], features, design),
            (names, [], design),
            (names, features, design[:-1]),
            (names, features, design[:-1] + design[:1]),
            (names, features, [{**row, "cell": "control_4"} for row in design]),
            (names, features + features[:1], design),
            (names, [replace(features[0], key="")], design),
            (names, [replace(features[0], values=features[0].values[:-1])], design),
            (names, [subject.Feature("a", "a", (Decimal(-1),) * 24)], design),
            (names, [subject.Feature("a", "a", (Decimal("NaN"),) * 24)], design),
            (names, [subject.Feature("a", "a", (Decimal(0),) * 24)], design),
        ]
        for arguments in cases:
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                subject.analyze_matrix(*arguments)


class ReceivingQualification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.names, self.features, self.design = fixture()
        directory = self.root / subject.ACCESSION
        directory.mkdir()
        matrix = io.StringIO(newline="")
        writer = csv.writer(matrix, delimiter="\t", lineterminator="\n")
        writer.writerow(["key", "symbol", "a", "b", *self.names])
        writer.writerows(
            [feature.key, feature.symbol, "", "", *feature.values] for feature in self.features
        )
        (directory / subject.COUNT_FILE).write_bytes(
            gzip.compress(matrix.getvalue().encode("cp1252"))
        )
        items = []
        for name in subject.SELECTED_FILES:
            path = directory / name
            if not path.exists():
                path.write_text("invented metadata", encoding="utf-8")
            raw = path.read_bytes()
            items.append(
                {
                    "kind": "external_source",
                    "source_record": subject.ACCESSION,
                    "path_in_repo": "bronze/" + name,
                    "size_bytes": len(raw),
                    "sha256": subject.digest(raw),
                }
            )
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(json.dumps({"objects": items}), encoding="utf-8")
        self.protocol = self.root / "protocol.json"
        self.protocol.write_text('{"invented":true}\n', encoding="utf-8")
        self.protocol_hash = subject.digest(self.protocol.read_bytes())
        self.helper = SimpleNamespace(
            samples=lambda path: [],
            neural=lambda rows: (self.design, {"rank": 9}),
            table=lambda *args: (self.names, {"invented": True}),
        )

    def run_fixture(self, public, private=None):
        with (
            patch.object(subject, "RELEASE", self.manifest),
            patch.object(subject, "RELEASE_SHA256", subject.digest(self.manifest.read_bytes())),
            patch.object(subject, "PROTOCOL", self.protocol),
            patch.object(subject, "qualifier", return_value=self.helper),
        ):
            return subject.run(self.root, public, self.protocol_hash, private)

    def test_actual_csv_export_and_pinned_readback_without_private_labels(self):
        output = self.root / "public"
        private = self.root / "private"
        result = self.run_fixture(output, private)
        self.assertEqual(result["results"]["eligible_features"], 2)
        self.assertFalse(result["population_inference"])
        self.assertEqual(len(result["public_objects"]), 2)
        for item in result["public_objects"]:
            self.assertEqual(subject.digest((output / item["file"]).read_bytes()), item["sha256"])
        with (output / "feature-response.csv").open() as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 8)
        self.assertNotIn("donor", rows[0])
        self.assertEqual((private / "donor-differences.csv").stat().st_mode & 0o777, 0o600)
        self.assertEqual(result["private_object"]["rows"], 32)
        with self.assertRaises(FileExistsError):
            self.run_fixture(output)
        no_private = self.run_fixture(self.root / "public-no-private")
        self.assertIsNone(no_private["private_object"])

    def test_pins_protocol_private_boundary_and_unregistered_decoy(self):
        with patch.object(subject, "PROTOCOL", self.protocol):
            with self.assertRaises(ValueError):
                subject.run(self.root, self.root / "public", "0" * 64)
            with self.assertRaises(ValueError):
                subject.run(
                    self.root, self.root / "public", self.protocol_hash, subject.ROOT / "private"
                )
        with (
            patch.object(subject, "RELEASE", self.manifest),
            patch.object(subject, "RELEASE_SHA256", subject.digest(self.manifest.read_bytes())),
        ):
            baseline = subject.verified_sources(self.root)
            (self.root / subject.ACCESSION / "unregistered-counts.gz").write_bytes(b"invented")
            self.assertEqual(baseline, subject.verified_sources(self.root))
            (self.root / subject.ACCESSION / subject.COUNT_FILE).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                subject.verified_sources(self.root)
            self.manifest.write_text('{"objects":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                subject.verified_sources(self.root)
            with (
                patch.object(subject, "RELEASE_SHA256", subject.digest(self.manifest.read_bytes())),
                self.assertRaises(ValueError),
            ):
                subject.verified_sources(self.root)

    def test_axis_disagreement_and_cli_receipt(self):
        self.helper.table = lambda *args: (list(reversed(self.names)), {})
        with self.assertRaises(ValueError):
            self.run_fixture(self.root / "axis-fail")
        with (
            patch.object(subject, "run", return_value={"results": {"invented": True}}),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(
                subject.main(
                    [
                        "--source-root",
                        str(self.root),
                        "--public-output",
                        str(self.root / "cli"),
                        "--frozen-protocol-sha256",
                        self.protocol_hash,
                    ]
                ),
                0,
            )
        with (
            patch.object(subject, "run", side_effect=ValueError("invented failure")),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(
                subject.main(
                    [
                        "--source-root",
                        str(self.root),
                        "--public-output",
                        str(self.root / "cli"),
                        "--frozen-protocol-sha256",
                        self.protocol_hash,
                    ]
                ),
                2,
            )

    def test_existing_qualifier_is_source_bound(self):
        self.assertTrue(callable(subject.qualifier().neural))
        with patch.object(subject, "QUALIFIER_SHA256", "0" * 64), self.assertRaises(ValueError):
            subject.qualifier()
        with patch.object(subject, "RANK_HELPER_SHA256", "0" * 64), self.assertRaises(ValueError):
            subject.qualifier()
        with (
            patch.object(subject.importlib.util, "spec_from_file_location", return_value=None),
            self.assertRaises(ValueError),
        ):
            subject.qualifier()


if __name__ == "__main__":
    unittest.main()
