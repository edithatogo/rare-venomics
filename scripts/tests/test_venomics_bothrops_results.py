"""Independent pair-count and finite-composition oracles on invented inputs."""

import importlib.util
import itertools
import json
import math
import random
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import venomics_bothrops_results as METHOD


def pair_count_u(values, labels):
    return sum(
        2 * (a > b) + (a == b)
        for a, la in zip(values, labels, strict=True)
        if la
        for b, lb in zip(values, labels, strict=True)
        if not lb
    )


def independent_exact(values, labels):
    """Cartesian binary label enumeration; pair comparisons, without ranks."""
    n1 = sum(labels)
    centre = n1 * (len(labels) - n1)
    observed = pair_count_u(values, labels)
    distribution = [
        pair_count_u(values, candidate)
        for candidate in itertools.product((False, True), repeat=len(labels))
        if sum(candidate) == n1
    ]
    extreme = sum(abs(value - centre) >= abs(observed - centre) for value in distribution)
    return observed, extreme, len(distribution)


def synthetic_source():
    groups = [f"invented-{i}" for i in range(13)]
    total = [METHOD.closed([Fraction((i + j) % 5 + 1) for j in range(13)]) for i in range(14)]
    unique = [METHOD.closed([Fraction((2 * i + j) % 7 + 1) for j in range(13)]) for i in range(14)]
    return (
        [f"invented-animal-{i}" for i in range(14)],
        groups,
        dict(zip(METHOD.METRICS, (total, unique), strict=True)),
        [i < 8 for i in range(14)],
    )


class NumericalQualification(unittest.TestCase):
    def test_exact_statistic_against_independent_pair_count_reference(self):
        generator = random.Random(20261211)
        for _ in range(80):
            n = generator.randrange(3, 9)
            values = [Fraction(generator.randrange(4), 3) for _ in range(n)]
            n1 = generator.randrange(1, n)
            labels = [i < n1 for i in range(n)]
            generator.shuffle(labels)
            expected = independent_exact(values, labels)
            received = METHOD.rank_test(values, labels)
            self.assertEqual(
                (received["doubled_u"], received["extreme_allocations"], received["allocations"]),
                expected,
            )
            self.assertEqual(received["p_exact"], expected[1] / expected[2])
            self.assertAlmostEqual(
                received["rank_biserial"], expected[0] / (n1 * (n - n1)) - 1, places=15
            )

    def test_known_ties_extremeness_complete_null_and_full_design(self):
        # Unequal tied groups distinguish absolute extremeness from twice a tail.
        tied = METHOD.rank_test(list(map(Fraction, (0, 0, 0, 1))), [False, False, False, True])
        self.assertEqual((tied["p_exact"], tied["rank_biserial"]), (0.25, 1))
        null = METHOD.rank_test([Fraction(2)] * 14, [i < 8 for i in range(14)])
        self.assertEqual(
            (null["p_exact"], null["rank_biserial"], null["allocations"]), (1, 0, 3003)
        )
        complete = METHOD.rank_test([Fraction(i) for i in range(14)], [i >= 6 for i in range(14)])
        self.assertEqual((complete["extreme_allocations"], complete["allocations"]), (2, 3003))
        self.assertEqual(complete["rank_biserial"], 1)
        reverse = METHOD.rank_test([Fraction(i) for i in range(14)], [i < 6 for i in range(14)])
        self.assertEqual(reverse["rank_biserial"], -1)
        self.assertEqual(complete["p_exact"], reverse["p_exact"])
        with self.assertRaises(ValueError):
            METHOD.rank_test([Fraction(1)], [True])
        with self.assertRaises(ValueError):
            METHOD.rank_test([Fraction(1)], [0])
        with self.assertRaises(ValueError):
            METHOD.rank_test([Fraction(1)], [True, False])

    def test_exact_rational_ties_and_permutation_invariance(self):
        # Float conversion would merge these distinct rational values.
        near = [Fraction(1), Fraction(1) + Fraction(1, 10**30), Fraction(2)]
        self.assertEqual(METHOD.doubled_ranks(near), [2, 4, 6])
        values = list(map(Fraction, (2, 2, 0, 1, 3, 3)))
        labels = [True, False, True, False, True, False]
        expected = METHOD.rank_test(values, labels)
        for order in ((5, 2, 4, 1, 3, 0), (1, 0, 3, 2, 5, 4)):
            self.assertEqual(
                METHOD.rank_test([values[i] for i in order], [labels[i] for i in order]), expected
            )

    def test_holm_full_family_and_order(self):
        probabilities = list(map(Fraction, ("0.01", "0.04", "0.03", "1")))
        expected = list(map(Fraction, ("0.04", "0.09", "0.09", "1")))
        self.assertEqual(METHOD.holm(probabilities), expected)
        self.assertEqual(METHOD.holm(probabilities[::-1]), expected[::-1])
        self.assertEqual(METHOD.holm([Fraction(0)] * 13), [Fraction(0)] * 13)
        self.assertEqual(METHOD.holm([Fraction(1)] * 13), [Fraction(1)] * 13)
        for invalid in (Fraction(-1), Fraction(2)):
            with self.assertRaises(ValueError):
                METHOD.holm([invalid])

    def test_descriptive_composition_known_answers(self):
        left = [Fraction(1), Fraction(0)]
        right = [Fraction(0), Fraction(1)]
        self.assertEqual(METHOD.hellinger(left, left), 0)
        self.assertEqual(METHOD.hellinger(left, right), 1)
        self.assertAlmostEqual(
            METHOD.hellinger(left, [Fraction(1, 4), Fraction(3, 4)]), math.sqrt(0.5)
        )
        self.assertEqual(
            METHOD.closed([Fraction(2), Fraction(6)]), [Fraction(1, 4), Fraction(3, 4)]
        )
        self.assertEqual(
            METHOD.closed([Fraction(20), Fraction(60)]), METHOD.closed([Fraction(2), Fraction(6)])
        )
        received = METHOD.summary([0, 1, 2, 3])
        self.assertEqual(
            [received[k] for k in ("q1", "median", "q3", "iqr")], [0.75, 1.5, 2.25, 1.5]
        )
        self.assertEqual(METHOD.summary([0])["zero_count"], 1)
        for values in ([], [Fraction(0)], [Fraction(-1), Fraction(2)]):
            with self.assertRaises(ValueError):
                METHOD.closed(values)
        for a, b in (
            ([], []),
            (left, [Fraction(1)]),
            (left, [Fraction(-1), Fraction(2)]),
            (left, [Fraction(1), Fraction(1)]),
        ):
            with self.assertRaises(ValueError):
                METHOD.hellinger(a, b)
        for values in ([], [math.inf], [math.nan]):
            with self.assertRaises(ValueError):
                METHOD.summary(values)

    def test_complete_family_omissions_and_animal_count(self):
        _, groups, profiles, positive = synthetic_source()
        result, omitted = METHOD.calculate(groups, profiles, positive)
        self.assertEqual(len(result["joint"]["primary_complete_family"]), 13)
        self.assertEqual(len(omitted), 14)
        self.assertTrue(all(len(family) == 13 for family in omitted))
        self.assertEqual({row["allocations"] for family in omitted for row in family}, {1287, 1716})
        self.assertTrue(
            all(row["allocations"] == 3003 for row in result["joint"]["primary_complete_family"])
        )
        self.assertEqual(result["joint"]["joint_exclusive_unique_tests"], 0)
        self.assertEqual(result["joint"]["all_omission_families_evaluated"], 14)
        self.assertFalse(result["joint"]["full_labelled_omission_families_retained"])
        for metric in METHOD.METRICS:
            for resolution, count in (("primary_11_families", 11), ("secondary_13_groups", 13)):
                item = result["animal"][metric][resolution]
                self.assertEqual(item["family_count"], count)
                self.assertEqual(item["dependent_pairwise_hellinger"]["n"], 91)
                self.assertEqual(item["biological_units"], 14)
        self.assertEqual(sum(METHOD.collapse_svmp(profiles[METHOD.METRICS[0]])[0]), 1)
        for operation in (
            lambda: METHOD.calculate(groups[:-1], profiles, positive),
            lambda: METHOD.collapse_svmp([[Fraction(1)]]),
            lambda: METHOD.animal_summary([], groups),
            lambda: METHOD.association_family([[Fraction(1)]], [True, False], groups),
        ):
            with self.assertRaises(ValueError):
                operation()

    def test_frozen_identity_private_boundary_and_cli_on_invented_source(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder)
            root, bundle = parent / "checkout", parent / "bundle"
            root.mkdir()
            bundle.mkdir()
            (root / "consumer.py").write_text("invented implementation\n")
            n1 = bundle / "n1.json"
            n1.write_text(
                json.dumps(
                    {"implementation_sha256": {"consumer.py": METHOD.digest(root / "consumer.py")}}
                )
            )
            with (
                patch.object(METHOD, "ROOT", root),
                patch.object(METHOD, "BUNDLE", bundle),
                patch.object(METHOD, "read_source", return_value=synthetic_source()),
            ):
                with self.assertRaises(ValueError):
                    METHOD.run(parent, n1_sha256="wrong")
                with self.assertRaises(ValueError):
                    METHOD.run(parent, n1_sha256=METHOD.digest(n1), private_output=root / "private")
                (root / "consumer.py").write_text("changed\n")
                with self.assertRaises(ValueError):
                    METHOD.run(parent, n1_sha256=METHOD.digest(n1))
                (root / "consumer.py").write_text("invented implementation\n")
                manifest = root / "research/releases/2026-12-11-v02-animal-originals/manifest.json"
                manifest.parent.mkdir(parents=True)
                manifest.write_text("invented manifest\n")
                result = METHOD.run(
                    parent, n1_sha256=METHOD.digest(n1), private_output=parent / "private"
                )
                saved = parent / "private/labelled-working-tables.json"
                self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
                self.assertEqual(result["private_working_tables"]["sha256"], METHOD.digest(saved))
                self.assertTrue(result["joint"]["full_labelled_omission_families_retained"])
                self.assertNotIn("invented-animal", json.dumps(result))
                self.assertEqual(len(json.loads(saved.read_text())["leave_one_pair_families"]), 14)
                with patch.object(
                    sys,
                    "argv",
                    [
                        "consumer",
                        "--source-root",
                        str(parent),
                        "--frozen-protocol-sha256",
                        METHOD.digest(n1),
                        "--out",
                        str(parent / "result.json"),
                    ],
                ):
                    METHOD.main()
                self.assertEqual(
                    json.loads((parent / "result.json").read_text())["biological_n"], 14
                )

    def test_fixed_dictionary_import_and_source_mapping_guards(self):
        self.assertTrue(callable(METHOD.qualified_module("joint").clinical_table))
        self.assertTrue(callable(METHOD.qualified_module("v02").numeric))
        with self.assertRaises(ValueError):
            METHOD.qualified_module("source-supplied-script")
        with (
            patch.object(importlib.util, "spec_from_file_location", return_value=None),
            self.assertRaises(ValueError),
        ):
            METHOD.qualified_module("joint")
        rows = {i: {1: ("text", f"group-{i}", None)} for i in range(123, 136)}
        for row in rows.values():
            row.update({i: ("n", "1", None) for i in (*range(2, 16), *range(18, 32))})
        animal = SimpleNamespace(
            GROUPS=[(f"group-{i}",) for i in range(123, 136)],
            numeric=lambda cell: Fraction(cell[1]),
        )
        clinical = SimpleNamespace(
            audit=lambda *_: None,
            clinical_table=lambda _: (
                [f"invented-{i}" for i in range(14)],
                {"endpoint": ["1"] * 8 + ["0"] * 6},
            ),
            FIELDS=[None] * 8 + ["endpoint"],
        )
        with (
            patch.object(
                METHOD,
                "qualified_module",
                side_effect=lambda name: animal if name == "v02" else clinical,
            ),
            patch.object(ET, "parse"),
            patch.object(METHOD.zipfile, "ZipFile"),
            patch.object(METHOD, "prepare", return_value=({"Planilha1": "invented"}, [])),
            patch.object(METHOD, "iter_rows", return_value=list(rows.items())),
        ):
            with self.assertRaisesRegex(ValueError, "closure"):
                METHOD.read_source(Path("invented"))
            for row in rows.values():
                row.update(
                    {
                        i: ("n", str(Fraction(6000 if i < 18 else 730, 13)), None)
                        for i in (*range(2, 16), *range(18, 32))
                    }
                )
            keys, groups, profiles, positive = METHOD.read_source(Path("invented"))
            self.assertEqual((len(keys), len(groups), sum(positive)), (14, 13, 8))
            self.assertTrue(
                all(sum(profile) == 1 for matrix in profiles.values() for profile in matrix)
            )
            clinical.clinical_table = lambda _: (keys, {"endpoint": ["1"] * 14})
            with self.assertRaisesRegex(ValueError, "cohort"):
                METHOD.read_source(Path("invented"))
            rows[123][1] = ("text", "unexpected", None)
            with self.assertRaisesRegex(ValueError, "labels"):
                METHOD.read_source(Path("invented"))


if __name__ == "__main__":
    unittest.main()
