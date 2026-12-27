# Discovery correlation under a complete synthetic null

Keep regional and pathway inference on hold. In the simulated drift row,
the discovery lock produced at least one false discovery in **669 of
4,096** regional replication families (16.33%, Wilson 95% interval
15.23–17.50%) and **853 of 4,096** pathway families (20.83%,
19.61–22.10%). These are artificial inputs. The rates say nothing about
the prevalence of drift or the error rate in actual cohorts.

## What changed across settings

The [design](design.md) specifies each setting and the
[full report](synthetic.json) records every count, interval, correlation
estimate and paired contrast. Each cell below counts pairs with at least
one adjusted rejection out of 4,096. Each family has 16,384 tested
members and 4,096 holds across those pairs. The independent exact-uniform
reference with four tests in five slots is 4%.

The inputs describe the simulated probes and genes. The four count
columns distinguish discovery (D) and replication (R) within each family.

| Inputs | Correlations | Regions D | Regions R | Pathways D | Pathways R |
| --- | --- | ---: | ---: | ---: | ---: |
| Independent | Estimated in discovery | 139 | 127 | 159 | 147 |
| Independent | Generating values | 183 | 157 | 175 | 168 |
| Stable | Estimated in discovery | 69 | 146 | 225 | 221 |
| Stable | Generating values | 109 | 79 | 199 | 205 |
| One-sided probes | Estimated in discovery | 140 | 262 | 225 | 221 |
| One-sided probes | Generating values | 155 | 155 | 199 | 205 |
| Statistic only | Estimated in discovery | 69 | 146 | 19 | 321 |
| Statistic only | Generating values | 109 | 79 | 199 | 205 |
| Drift | Estimated in discovery | 112 | 669 | 181 | 853 |
| Drift | True discovery values in both cohorts | 128 | 635 | 165 | 861 |
| Drift | Generating values per cohort | 128 | 107 | 165 | 214 |

Even exact discovery correlations carried into a different replication
distribution produce high error rates here. Comparing the true discovery
lock to the generating values in each cohort gives paired differences
of 12.89 percentage points for regions and 15.80 for pathways. The paired
Monte Carlo standard errors are 0.52 and 0.57 percentage points. The
statistic-only row also illustrates how estimating dependence from the
test statistics themselves can change discovery and replication behavior.

Joint transfer asks a different question. Under the estimated drift lock,
three pairs had at least one common adjusted regional hit and six pairs
had a common adjusted pathway hit with matching nonzero direction. Both
denominators are all 4,096 pairs. These counts cannot estimate conditional
replication of true findings. The regional test supplies no direction.

Only the line wrap in the design changed after the run. The
[review](review.json) records the exact prior text, its replacement and the
earlier hashes. With the revised digest pin, the clean replay changed only
the two affected source hashes in the report. All settings, counts and
estimates matched the earlier run.

## Limits and independent checks

The runner includes the adjacent pair in the two-probe hold when estimating
correlation. Brown uses the same covariance polynomial for one- and
two-sided inputs. The pathway test approximates the variance of a
competitive mean whose background contains other correlated sets. The
generating comparator retains these approximations. The simulations do
not justify picking a method, adapting the lock to a replication result
or changing a prior protocol. A new question would require a prospective
correlation strategy, admission and separate N1 review.

The [numerical reference](reference.py) draws the same standard normals
and independently implements the covariance transformations, correlation
estimates, tail areas, full-family adjustment and paired checks using
NumPy 2.3.5 and SciPy 1.17.0. It reproduces all 11 settings. The
[review](review.json) records the shared assumptions and repairs.

From the repository root, use the pinned Python 3.15.2 release environment
for the first command. The optional second command uses Python 3.12 and
the numerical libraries above on the recorded revision.

```sh
out=$(mktemp)
PYTHONPATH=scripts python scripts/tests/t02_discovery_null.py > "$out"
cmp "$out" research/qualification/t02-discovery-null-2026-12-27/synthetic.json
python3.12 research/qualification/t02-discovery-null-2026-12-27/reference.py
```

The hosted synthetic check uses a separate attempt-specific artifact.
Compare its report to the saved file after verifying the workflow
revision, job, source tree, archive digest and attempt. This diagnostic
never reads participant inputs. The independent scientific admission
requirements in the [T02 plan](../../../conductor/tracks/t02-kabuki/plan.md)
remain in effect.
