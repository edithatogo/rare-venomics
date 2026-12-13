"""Independent finite-permutation checks and immutable-input controls."""

import itertools
import json
import math
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import venomics_bothrops_extension as METHOD


def independent_ranks(values):
    return [sum((other < v) - (other > v) for other in values) for v in values]


def oracle(values, levels):
    # Pair comparisons produce centered doubled ranks without sorting/ranking code.
    x = independent_ranks(values)
    y = independent_ranks(levels)
    observed = sum(a * b for a, b in zip(x, y, strict=True))
    distribution = [
        sum(a * b for a, b in zip(x, candidate, strict=True))
        for candidate in set(itertools.permutations(y))
    ]
    extreme = sum(abs(v) >= abs(observed) for v in distribution)
    variance = sum(v * v for v in x) * sum(v * v for v in y)
    return observed, variance, extreme, len(distribution)


def fixture():
    groups = [f"invented-{i}" for i in range(13)]
    total = [[Fraction(0 if j == 0 else (i + j) % 5) for j in range(13)] for i in range(14)]
    alternate = [[Fraction(0 if j == 0 else (2 * i + j) % 7) for j in range(13)] for i in range(14)]
    return (
        groups,
        dict(zip(METHOD.METRICS, (total, alternate), strict=True)),
        dict(
            zip(
                METHOD.ENDPOINTS,
                (
                    [0] * 8 + [1] * 6,
                    [0] * 11 + [1] * 3,
                    [1] * 3 + [2] * 9 + [3] * 2,
                    [0] * 9 + [1] * 5,
                ),
                strict=True,
            )
        ),
        [i < 8 for i in range(14)],
    )


class OrdinalMethod(unittest.TestCase):
    def test_complete_multiset_against_permutation_oracle(self):
        for values, levels in (
            ([0, 1, 2, 3], [1, 2, 2, 3]),
            ([0, 0, 1, 1, 2], [1, 1, 2, 2, 3]),
            ([3, 0, 1, 1, 2, 3], [1, 2, 3, 2, 1, 2]),
        ):
            expected = oracle(values, levels)
            observed = METHOD.ordinal_test(list(map(Fraction, values)), levels)
            self.assertEqual(
                tuple(
                    observed[k]
                    for k in (
                        "exact_rank_covariance",
                        "exact_variance_product",
                        "extreme_allocations",
                        "allocations",
                    )
                ),
                expected,
            )
            self.assertEqual(observed["p_exact"], expected[2] / expected[3])
            self.assertAlmostEqual(observed["effect"], expected[0] / math.sqrt(expected[1]))
        self.assertEqual(
            METHOD.ordinal_test(list(map(Fraction, range(4))), [1, 2, 2, 3])["p_exact"], 1 / 6
        )

    def test_constant_reversal_reordering_and_rational_ties(self):
        values = [Fraction(1), Fraction(1) + Fraction(1, 10**30), Fraction(2), Fraction(3)]
        levels = [1, 2, 2, 3]
        received = METHOD.ordinal_test(values, levels)
        self.assertEqual(received, METHOD.ordinal_test(values[::-1], levels[::-1]))
        reversed_result = METHOD.ordinal_test(values, [4 - v for v in levels])
        self.assertEqual(received["p_exact"], reversed_result["p_exact"])
        self.assertEqual(received["effect"], -reversed_result["effect"])
        constant = METHOD.ordinal_test([Fraction(2)] * 14, [1] * 3 + [2] * 9 + [3] * 2)
        self.assertEqual(
            (constant["effect"], constant["p_exact"], constant["allocations"]), (None, 1, 20020)
        )
        self.assertIsNone(METHOD.effect([Fraction(2)] * 4, levels, ordinal=True))
        self.assertEqual(METHOD.effect(values, levels, ordinal=True), received["effect"])
        with self.assertRaises(ValueError):
            METHOD.ordinal_test([], [])
        with self.assertRaises(ValueError):
            METHOD.ordinal_test(values, [True, 2, 2, 3])
        with self.assertRaises(ValueError):
            METHOD.ordinal_test(values, [1, 2, 2, 2])
        with self.assertRaises(ValueError):
            METHOD.effect(values, [0, 0, 0, 0], ordinal=False)
        labels = [False, True, False, True]
        self.assertEqual(
            METHOD.effect(values, list(map(int, labels)), ordinal=False),
            METHOD.rank_test(values, labels)["rank_biserial"],
        )

    def test_full_family_no_cherry_picked_omissions_or_adjustments(self):
        public, private = METHOD.calculate(*fixture())
        self.assertEqual((len(public["primary"]), len(private)), (52, 52))
        self.assertEqual(sum(len(r["effects"]) for r in private), 728)
        self.assertEqual(len(public["endpoint_overlap"]), 6)
        self.assertTrue(
            all(sum(c["n"] for c in r["counts"]) == 14 for r in public["endpoint_overlap"])
        )
        self.assertEqual(len(public["original13_combined_sensitivity"]), 13)
        ordered = sorted(public["primary"], key=lambda r: r["p_exact"])
        running = Fraction(0)
        for rank, row in enumerate(ordered):
            running = max(
                running,
                min(
                    Fraction(1),
                    (52 - rank) * Fraction(row["extreme_allocations"], row["allocations"]),
                ),
            )
            self.assertEqual(Fraction(row["holm52_numerator"], row["holm52_denominator"]), running)
        ordinal_constant = next(
            r for r in public["primary"] if r["endpoint"] == "edema" and r["group"] == "invented-0"
        )
        self.assertEqual(ordinal_constant["leave_one_pair"]["undefined"], 14)
        self.assertIsNone(ordinal_constant["alternate_effect"])
        bad = list(fixture())
        bad[0] = bad[0][:-1]
        with self.assertRaises(ValueError):
            METHOD.calculate(*bad)


class SourceAndFreeze(unittest.TestCase):
    def test_source_endpoint_axes_counts_and_composite(self):
        _, _, endpoints, _ = fixture()
        keys = [f"invented-{i}" for i in range(14)]
        table = {field: list(map(str, endpoints[name])) for name, field in METHOD.ENDPOINTS.items()}
        table[METHOD.ENDPOINTS["recorded_complication_48h_row"]] = ["0"] * 9 + ["abscess"] * 5
        clinical = SimpleNamespace(clinical_table=lambda _: (keys, table))
        with (
            patch.object(METHOD, "qualified_module", return_value=clinical),
            patch.object(METHOD.ET, "parse"),
        ):
            self.assertEqual(METHOD.read_endpoints(Path("unused"), keys), endpoints)
            with self.assertRaises(ValueError):
                METHOD.read_endpoints(Path("unused"), keys[::-1])
            table["Edema*"][0] = "2"
            with self.assertRaises(ValueError):
                METHOD.read_endpoints(Path("unused"), keys)

    def test_run_rejects_mutation_and_keeps_labelled_material_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()
            (repo / ".git").mkdir()
            (repo / "method.py").write_text("immutable implementation\n")
            source_objects = []
            for i in range(4):
                path = root / f"invented-source-{i}"
                path.write_text("fixed invented source")
                source_objects.append(
                    {
                        "local_path": path.name,
                        "size_bytes": path.stat().st_size,
                        "sha256": METHOD.digest(path),
                    }
                )
            specification = repo / "bothrops-specification.json"
            specification.write_text(json.dumps({"source_objects": source_objects}))
            n1 = {
                "status": "N1_frozen",
                "specification_sha256": METHOD.digest(repo / "bothrops-specification.json"),
                "implementation_sha256": {"method.py": METHOD.digest(repo / "method.py")},
            }
            freeze = root / "n1.json"
            freeze.write_text(json.dumps(n1))
            groups, profiles, endpoints, positive = fixture()
            source = ([f"private-key-{i}" for i in range(14)], groups, profiles, positive)
            with (
                patch.object(METHOD, "ROOT", repo),
                patch.object(METHOD, "BUNDLE", repo),
                patch.object(METHOD, "IMPLEMENTATION", ("method.py",)),
                patch.object(METHOD, "read_source", return_value=source),
                patch.object(METHOD, "read_endpoints", return_value=endpoints),
                patch.object(
                    METHOD, "read_clinical_literals", return_value={"invented": ["abscess"]}
                ),
            ):
                with self.assertRaisesRegex(ValueError, "identity"):
                    METHOD.run(root, freeze, "0" * 64, root / "out")
                with self.assertRaisesRegex(ValueError, "outside Git"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), repo / "out")
                result = METHOD.run(root, freeze, METHOD.digest(freeze), root / "out")
                self.assertNotIn("private-key", json.dumps(result))
                self.assertEqual(
                    len(json.loads((root / "out/working.json").read_text())["keys"]), 14
                )
                self.assertEqual(
                    result["private_working_sha256"], METHOD.digest(root / "out/working.json")
                )
                (root / "invented-source-0").write_text("changed source bytes")
                with self.assertRaisesRegex(ValueError, "source differs"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), root / "out2")
                (root / "invented-source-0").write_text("fixed invented source")
                specification.write_text(json.dumps({"source_objects": source_objects[:3]}))
                n1["specification_sha256"] = METHOD.digest(specification)
                freeze.write_text(json.dumps(n1))
                with self.assertRaisesRegex(ValueError, "source inventory"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), root / "out2")
                (repo / "method.py").write_text("mutation")
                with self.assertRaisesRegex(ValueError, "implementation changed"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), root / "out2")
                n1["implementation_sha256"] = {}
                freeze.write_text(json.dumps(n1))
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), root / "out2")
                n1["status"] = "draft"
                freeze.write_text(json.dumps(n1))
                with self.assertRaisesRegex(ValueError, "unfrozen"):
                    METHOD.run(root, freeze, METHOD.digest(freeze), root / "out2")

    def test_cli_serialization(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result.json"
            arguments = [
                "method",
                "--source",
                tmp,
                "--n1",
                tmp,
                "--n1-sha256",
                "a" * 64,
                "--private-out",
                tmp,
                "--out",
                str(out),
            ]
            with (
                patch.object(sys, "argv", arguments),
                patch.object(METHOD, "run", return_value={"complete": True}),
            ):
                METHOD.main()
            self.assertEqual(json.loads(out.read_text()), {"complete": True})


if __name__ == "__main__":
    unittest.main()
