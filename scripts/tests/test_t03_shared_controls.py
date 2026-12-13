"""Exact synthetic shared-control benchmark, not a limma receiver or a meta-analysis."""

import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from post_qc_design import rank


def design(groups, values):
    """Use B as baseline so the second coefficient directly estimates A minus B."""
    if len(groups) != len(values) or any(type(value) is not int for value in values):
        raise ValueError("expected one integer per synthetic row")
    if set(groups) - set("ABC"):
        raise ValueError("unknown group")
    x = [[1, int(group == "A"), int(group == "C")] for group in groups]
    if rank(x) != 3:
        raise ValueError("singular design")
    if len(x) == 3:
        raise ValueError("no residual df")
    return x


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


class SharedControlsTests(unittest.TestCase):
    def check_contrasts(self, groups, values, inverse_times_12):
        # Fixed fixture inverses avoid implementing a solver. Check (X'X)V = I exactly.
        x = design(groups, values)
        columns = list(zip(*x, strict=True))
        gram = [[dot(a, b) for b in columns] for a in columns]
        v = [[Fraction(n, 12) for n in row] for row in inverse_times_12]
        self.assertEqual(
            [[dot(row, col) for col in zip(*v, strict=True)] for row in gram],
            [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        )
        xty = [dot(col, values) for col in columns]
        beta = [dot(row, xty) for row in v]
        rss = sum((y - dot(row, beta)) ** 2 for row, y in zip(x, values, strict=True))
        s2 = rss / (len(x) - rank(x))

        def covariance(left, right):
            return s2 * dot(left, [dot(row, right) for row in v])

        ac, bc, ab = (0, 1, -1), (0, 0, -1), (0, 1, 0)
        # Independent group-mean calculation, with C shared by both comparisons.
        by_group = [[y for g, y in zip(groups, values, strict=True) if g == key] for key in "ABC"]
        means = [Fraction(sum(ys), len(ys)) for ys in by_group]
        a, b, c = means
        within = sum((y - mean) ** 2 for ys, mean in zip(by_group, means, strict=True) for y in ys)
        pooled = within / sum(len(ys) - 1 for ys in by_group)
        self.assertEqual(s2, pooled)
        va, vb, vc = (pooled / len(ys) for ys in by_group)
        self.assertEqual([dot(k, beta) for k in (ac, bc, ab)], [a - c, b - c, a - b])
        self.assertEqual(covariance(ac, ac), va + vc)
        self.assertEqual(covariance(bc, bc), vb + vc)
        self.assertEqual(covariance(ac, bc), vc)
        self.assertEqual(covariance(ab, ab), va + vb)

        naive = covariance(ac, ac) + covariance(bc, bc)
        self.assertGreater(naive, covariance(ab, ab))
        self.assertEqual(naive - 2 * covariance(ac, bc), covariance(ab, ab))

    def test_balanced(self):
        self.check_contrasts(
            "AAABBBCCC",
            (3, 4, 5, 0, 1, 2, -2, -1, 0),
            ((4, -4, -4), (-4, 8, 4), (-4, 4, 8)),
        )

    def test_unbalanced_interleaved(self):
        self.check_contrasts(
            "CABCBACBC",
            (0, 0, 1, 1, 3, 2, 3, 5, 4),
            ((4, -4, -4), (-4, 10, 4), (-4, 4, 7)),
        )

    def test_singular_and_saturated_designs(self):
        for groups in ("AABB", "AACC", "BBCC"):
            with self.subTest(groups=groups), self.assertRaisesRegex(ValueError, "singular"):
                design(groups, (1, 2, 3, 4))
        with self.assertRaisesRegex(ValueError, "no residual df"):
            design("ABC", (1, 2, 3))

    def test_invalid_rows(self):
        with self.assertRaisesRegex(ValueError, "unknown group"):
            design("ABC?", (1, 2, 3, 4))
        for values in ((1, 2, 3), (1, 2, 3, float("nan")), (1, 2, 3, True)):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, "one integer"):
                design("ABCC", values)
