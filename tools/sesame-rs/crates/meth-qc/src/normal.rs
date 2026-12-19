// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2000-2024 The R Core Team
// Copyright (C) 2003 The R Foundation
// Copyright (C) 1998 Ross Ihaka
// Copyright (C) 2026 Rare-Venomics contributors.
//
// Lower-tail, non-logarithmic adaptation of R 4.5.2 src/nmath/pnorm.c.
// Modified 19 December 2026; see NOTICE.md for the changed scope.
// Source revision de4b0ef2fe1c5e4ff2ef7e53c9d56550e7dfadb1,
// Git blob 8006fd6df425521cee5e95d8d88d68de789ba387. See NOTICE.md.
// R's original is GPL version 2 or (at your option) any later version.
// Supplied without warranty; see LICENSE. The unused upper/log branches
// are omitted. Preserve operation order and the final 1 - CDF in detection.

// Rmath.h0.in at the same release, blob 391a9b30463b351db6caa799e18fc8717adb8488.
// Constant-value provenance: Copyright (C) 1998-2025 The R Core Team;
// Copyright (C) 2004 The R Foundation; upstream header LGPL-2.1-or-later.
// Only the two mathematical decimal constants are retained, not header code.
// Preserve these source literals for the qualified R build, not a different
// library's constant spelling.
#[allow(clippy::excessive_precision, clippy::approx_constant)]
const SQRT_32: f64 = 5.656854249492380195206754896838;
#[allow(clippy::excessive_precision, clippy::approx_constant)]
const INV_SQRT_TWO_PI: f64 = 0.398942280401432677939946059934;

// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const A: [f64; 5] = [
    2.2352520354606839287,
    161.02823106855587881,
    1067.6894854603709582,
    18154.981253343561249,
    0.065682337918207449113,
];
// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const B: [f64; 4] = [
    47.20258190468824187,
    976.09855173777669322,
    10260.932208618978205,
    45507.789335026729956,
];
// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const C: [f64; 9] = [
    0.39894151208813466764,
    8.8831497943883759412,
    93.506656132177855979,
    597.27027639480026226,
    2494.5375852903726711,
    6848.1904505362823326,
    11602.651437647350124,
    9842.7148383839780218,
    1.0765576773720192317e-8,
];
// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const D: [f64; 8] = [
    22.266688044328115691,
    235.38790178262499861,
    1519.377599407554805,
    6485.558298266760755,
    18615.571640885098091,
    34900.952721145977266,
    38912.003286093271411,
    19685.429676859990727,
];
// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const P: [f64; 6] = [
    0.21589853405795699,
    0.1274011611602473639,
    0.022235277870649807,
    0.001421619193227893466,
    2.9112874951168792e-5,
    0.02307344176494017303,
];
// Exact upstream decimal coefficients; do not round the source literals.
#[allow(clippy::excessive_precision)]
const Q: [f64; 5] = [
    1.28426009614491121,
    0.468238212480865118,
    0.0659881378689285515,
    0.00378239633202758244,
    7.29751555083966205e-5,
];

fn split_exponential(value: f64, factor: f64) -> f64 {
    let coarse = (value * 16.0).trunc() / 16.0;
    let delta = (value - coarse) * (value + coarse);
    (-coarse * (coarse * 0.5)).exp() * (-delta * 0.5).exp() * factor
}

/// R's lower CDF for a finite standard-normal variate.
pub(crate) fn lower_cdf(x: f64) -> f64 {
    let y = x.abs();
    if y <= 0.67448975 {
        let (mut numerator, mut denominator) = (0.0, 0.0);
        if y > f64::EPSILON * 0.5 {
            let square = x * x;
            numerator = A[4] * square;
            denominator = square;
            for i in 0..3 {
                numerator = (numerator + A[i]) * square;
                denominator = (denominator + B[i]) * square;
            }
        }
        return 0.5 + x * (numerator + A[3]) / (denominator + B[3]);
    }
    let small = if y <= SQRT_32 {
        let mut numerator = C[8] * y;
        let mut denominator = y;
        for i in 0..7 {
            numerator = (numerator + C[i]) * y;
            denominator = (denominator + D[i]) * y;
        }
        split_exponential(y, (numerator + C[7]) / (denominator + D[7]))
    } else if -38.4674 < x && x < 8.2924 {
        let reciprocal_square = 1.0 / (x * x);
        let mut numerator = P[5] * reciprocal_square;
        let mut denominator = reciprocal_square;
        for i in 0..4 {
            numerator = (numerator + P[i]) * reciprocal_square;
            denominator = (denominator + Q[i]) * reciprocal_square;
        }
        let correction = reciprocal_square * (numerator + P[4]) / (denominator + Q[4]);
        let factor = (INV_SQRT_TWO_PI - correction) / y;
        split_exponential(x, factor)
    } else {
        return if x > 0.0 { 1.0 } else { 0.0 };
    };
    if x > 0.0 { 1.0 - small } else { small }
}

#[cfg(test)]
mod tests {
    use super::lower_cdf;

    #[test]
    fn native_lower_cdf_keeps_symmetry_bounds_and_known_answers() {
        for (x, expected) in [
            (0.0, 0.5),
            (1.0, 0.8413447460685429),
            (2.0, 0.9772498680518208),
            (3.0, 0.9986501019683699),
            (-8.0, 6.220960574271785e-16),
            (-38.0, 2.88542835e-316),
            (8.2924, 1.0),
            (-38.4674, 0.0),
        ] {
            let actual = lower_cdf(x);
            if expected > 0.0 && expected < 1e-12 {
                assert!((actual / expected - 1.0).abs() <= 1e-8);
            } else {
                assert!((actual - expected).abs() <= 1e-15);
            }
            assert!((0.0..=1.0).contains(&actual));
        }
        let mut previous = 0.0;
        for i in -4000..=4000 {
            let x = f64::from(i) / 100.0;
            let current = lower_cdf(x);
            assert!(current >= previous);
            assert!((current + lower_cdf(-x) - 1.0).abs() <= 2.0 * f64::EPSILON);
            previous = current;
        }
    }
}
