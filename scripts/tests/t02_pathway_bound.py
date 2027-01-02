"""Finite enclosures for one contrast under the original synthetic complete null.

See research/qualification/t02-synthetic-dependence-2026-12-31/README.md.
Only the named synthetic design is considered. No participant input,
method selection, empirical calibration, or scientific admission is supported.
This module uses integers and fractions exclusively for all bounds.
"""

import json
from fractions import Fraction as Q
from math import comb, isqrt

SCALE = 10**16
GRIDS = (2048, 4096)
CASES = (
    (Q(0), Q(0)),
    (Q(1, 5), Q(1, 5)),
    (Q(1, 20), Q(1, 20)),
    (Q(7, 20), Q(7, 20)),
    (Q(7, 20), Q(1, 20)),
)
DF = (1, 3, 9, 2, 11)


def check(condition, why):
    if not condition:
        raise ValueError(why)


def atan_inverse(n):
    """Bracket atan(1/n) by consecutive alternating-series partial sums."""
    terms = [Q((-1) ** k, (2 * k + 1) * n ** (2 * k + 1)) for k in range(18)]
    return sum(terms), sum(terms[:-1])


def pi_bounds():
    a, b = atan_inverse(5)
    c, d = atan_inverse(239)
    lo, hi = 16 * a - 4 * d, 16 * b - 4 * c
    check(Q(314159, 100000) < lo < hi < Q(314160, 100000), "Machin identity bounds")
    return lo, hi


def polynomial(x):
    # Integral from zero to sqrt(x) of (1-z^2)^12, divided by sqrt(x).
    return sum(Q((-1) ** k * comb(12, k), 2 * k + 1) * x**k for k in range(13))


def t_equation(u):
    check(type(u) is Q and u >= 0, "t square")
    x = u / (u + 26)
    return x * polynomial(x) ** 2 - (Q(99, 100) * polynomial(Q(1))) ** 2


def root_bracket(f, hi):
    lo = Q(0)
    check(type(hi) is Q and f(lo) < 0 < f(hi), "root endpoints")
    for _ in range(56):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    check(f(lo) < 0 <= f(hi) and 0 < lo < hi, "outward root")
    return lo, hi


def weights(r, a, t2, upper):
    """Return rational upper or lower bounds on all five negative weights."""
    check(
        (r, a) in CASES and all(type(x) is Q for x in (r, a, t2)) and type(upper) is bool,
        "fixed scenario",
    )
    v = (1 + 3 * r) / 4 + (2 + 3 * r) / 48
    w = (2 + 3 * r) / 2
    cov2 = 6 * (3 * r / 24) ** 2
    c = t2 * ((1 + 3 * a) / 4 + Q(1, 24)) / 26
    det = c * (v * w - cov2)
    check(det > 0, "nondegenerate quadratic")
    low, high = root_bracket(lambda x: x * x - (v - c * w) * x - det, Q(2))
    pos = low if upper else high
    actual = [
        det / pos**2,
        c * (1 - r) / ((1 - a) * pos),
        c * (1 - r) / pos,
        c * (1 + 3 * r) / pos,
        c / pos,
    ]
    bounds = tuple((x * SCALE).__ceil__() if upper else (x * SCALE).__floor__() for x in actual)
    check(
        all(
            j > 0 and (Q(j, SCALE) >= t if upper else Q(j, SCALE) <= t)
            for j, t in zip(bounds, actual, strict=True)
        ),
        "weight bracketing",
    )
    return bounds


def integrand_floor(i, n, ws):
    # y = 1+(8i/n)^2 = u/d. Square the positive integrand then bound the root.
    d = n * n
    u = d + 64 * i * i
    s = d * SCALE
    numerator = SCALE**2 * d**2 * s ** sum(DF)
    denominator = u * u
    for w, df in zip(ws, DF, strict=True):
        denominator *= (s + u * w) ** df
    k = isqrt(numerator // denominator)
    check(k * k * denominator <= numerator < (k + 1) ** 2 * denominator, "square root")
    return k


def enclosure(r, a, n, t, pi):
    check(n in GRIDS and type(n) is int, "fixed grid")
    # Increasing t^2 can only decrease the event. Enclose the exact cutoff
    # with two separate events before using the monotonicity in the weights.
    high = weights(r, a, t[1], True)
    low = weights(r, a, t[0], False)
    check(all(u <= v for u, v in zip(low, high, strict=True)), "nested weights")
    right = sum(integrand_floor(i, n, high) for i in range(1, n + 1))
    left = sum(integrand_floor(i, n, low) + 1 for i in range(n))
    # For x >= 8 bound the product by its value at 8 and 1/(1+x^2) by x^-2.
    tail = Q(65 * (integrand_floor(n, n, low) + 1), 8 * SCALE)
    lo = Q(16 * right, n * SCALE) / pi[1]
    hi = 2 * (Q(8 * left, n * SCALE) + tail) / pi[0]
    check(0 < lo < hi < 1, "probability interval")
    return lo, hi


def display(q, upper):
    scale = 10**12
    n = (q * scale).__ceil__() if upper else (q * scale).__floor__()
    m, s = divmod(n, scale)
    return f"{m}.{s:012d}"


def compute():
    pi = pi_bounds()
    t = root_bracket(t_equation, Q(16))
    out = []
    for r, a in CASES:
        last = None
        for n in GRIDS:
            lo, hi = enclosure(r, a, n, t, pi)
            check(hi - lo < Q(1, 1000), "grid too wide")
            if last:
                check(last[0] <= lo < hi <= last[1], "grid refinement")
            if r == 0:
                check(lo < Q(1, 100) < hi, "independence")
            last = lo, hi
            out.append(
                dict(
                    true_correlation=str(r),
                    fixed_assumption=str(a),
                    intervals=n,
                    lower=display(lo, False),
                    upper=display(hi, True),
                    lower_exceeds_family_level=lo > Q(1, 20),
                )
            )
    return dict(
        scope="synthetic_complete_null_fixed_assumptions",
        scientific_admission=False,
        tested=4,
        held=1,
        planned=5,
        family_level="1/20",
        single_test_cutoff="1/100",
        squared_t_cutoff=[display(t[0], False), display(t[1], True)],
        integer_scale=SCALE,
        rows=out,
    )


if __name__ == "__main__":
    print(json.dumps(compute(), indent=2, sort_keys=True))
