# A fixed-correlation counterexample in the synthetic pathway test

**Retain the hold on regional and pathway inference.** In the
[synthetic design][design], let replication have a within-set correlation
of 0.35 and hold the assumed correlation at the discovery generating value
of 0.05. In that setting, the probability that a single null pathway crosses
the 1% cutoff lies between 5.2708% and 5.2892%. This calculation concerns
the fixed assumption in the artificial Gaussian model. It gives no error
rate for the fitted discovery estimate or for participants.

## Why a single pathway suffices

The [original comparison][original] tests four sets and keeps one hold in
the five-slot Benjamini–Hochberg family. If one nominal probability is
strictly below 0.05 divided by five, the procedure rejects at least one
hypothesis. All tested nulls here are true. The false discovery rate equals
the probability of any rejection. That probability is at least the
single-set probability, whose lower bound exceeds 5%. This argument
allows the sets to share their comparison background.

The [saved bounds][result] cover the following fixed cases. Percentages
round outwards. The first row checks the independent reference. The
0.05 to 0.05 row adds a matched control.

| True correlation | Assumed correlation | Single-set probability at 1% |
| ---: | ---: | ---: |
| 0 | 0 | 0.9978% to 1.0022% |
| 0.20 | 0.20 | 1.1483% to 1.1532% |
| 0.05 | 0.05 | 1.0396% to 1.0441% |
| 0.35 | 0.35 | 1.2560% to 1.2613% |
| 0.35 | 0.05 | 5.2708% to 5.2892% |

## Calculation

Use the same two-sided statistic and 26 nominal degrees of freedom as
the [independent reference][reference]. The four groups of four standard
normals are independent across groups with common correlation `r` within
a group. There are 12 other independent standard normals. Write `a` for
the fixed assumed correlation. The selected group mean `x`, the mean
`b` of the other three groups and the remaining background mean `u`
are independent. Their respective variances are `(1+3r)/4`, `(1+3r)/12`
and `1/12`.

The contrast is `D = x - (b+u)/2`. The complement contributes the
between-group term `L²`, where `L = sqrt(6) (b-u)`. The remaining
sum of squares `S` is independent of both by the Gaussian orthogonal
decomposition. It comprises four independent chi-squares.

| Component | Degrees of freedom | Weight |
| --- | ---: | --- |
| Selected group residuals | 3 | `(1-r)/(1-a)` |
| Other group residuals | 9 | `1-r` |
| Differences among the other group means | 2 | `1+3r` |
| Other background residuals | 11 | 1 |

At the two-sided 1% t cutoff `t`, the event is `D² - cL² > cS`, with
`c = t² ((1+3a)/4 + 1/24) / 26`. Write `V = Var(D) = (1+3r)/4 + (2+3r)/48`
and `W = Var(L) = (2+3r)/2`. The squared covariance is `6(3r/24)²`.
The two nonzero eigenvalues of the Gaussian quadratic form are `λ` and
`-ν`. Their sum is `V - cW` and `λν = c(VW - Cov(D,L)²)`.

Divide by the positive eigenvalue. One standard normal square must exceed
an independent weighted sum of chi-squares. Its weights are `ν/λ` with
one degree of freedom and the four table weights multiplied by `c/λ`.
Craig's integral for the two-sided normal tail, with `z = cot(θ)`, gives
the following integral over zero to infinity. Each factor uses a weight
`w` and its degrees of freedom `d`.

```text
(2/π) ∫ product[(1+w(1+z²))^(-d/2)] / (1+z²) dz
```

The [standard-library calculation][code] brackets the squared t cutoff
by integrating the polynomial `(1-y²)^12` to `t / sqrt(26+t²)` and
normalizing by the integral to one. It bounds the positive root of the
quadratic using rational arithmetic. It encloses π with alternating
arctangent sums and uses integer square roots to bound the integrand.
The integrand decreases on the positive half-line. Left and right sums
on zero to eight bracket the finite integral. The rest is bounded by the
product at eight times the integral of `1/z²` from eight onwards.
The 4,096-interval bounds lie inside the 2,048-interval bounds.

## Reproduce the fixed comparison

From the repository root with the project Python environment active, run

```sh
python scripts/tests/t02_pathway_bound.py
python -m unittest discover -s scripts/tests -p 'test_t02_pathway_bound.py'
```

The [tests][tests] compare the complete output to the pinned receipt and
check the source design, cases, bounds, held slot and false scientific
admission. They run in the shared harness. No dedicated study job or
original data is required for this check. The continuous model gives
zero probability to exact threshold ties. Floating-point equality at
a cutoff is a separate implementation question.

This retrospective method check leaves the original discovery lock,
the accepted CpG analysis, all synthetic observations and the current
protocol unchanged. Wider inference still requires an independently
qualified covariance strategy, its own freeze and cohort admission.

[code]: ../../../scripts/tests/t02_pathway_bound.py
[design]: ../t02-discovery-null-2026-12-27/design.md
[original]: ../t02-discovery-null-2026-12-27/README.md
[reference]: ../t02-discovery-null-2026-12-27/reference.py
[result]: fixed-icc.json
[tests]: ../../../scripts/tests/test_t02_pathway_bound.py
