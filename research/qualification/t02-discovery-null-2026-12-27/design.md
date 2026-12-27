# Synthetic check of the discovery lock

This diagnostic exercises the existing T02 runner under a global Gaussian
null. It uses no participant files. It cannot admit a method, change a
protocol or qualify a scientific result. These design choices were recorded
locally before this exercise. There is no independent timestamp attestation.

## Fixed design

Use 4,096 independent discovery and replication pairs per row. Use seed
20261227 with the same random numbers across rows and both methods. The
first two numbers are the within-region AR(1) lag correlation and the
within-set common correlation. The second pair sets replication dependence.

| Row | Discovery | Replication | Probe tails | Set correlation estimate |
| --- | --- | --- | --- | --- |
| independent | 0, 0 | 0, 0 | two | residuals |
| stable | 0.55, 0.20 | 0.55, 0.20 | two | residuals |
| one_sided | 0.55, 0.20 | 0.55, 0.20 | one | residuals |
| statistic_only | 0.55, 0.20 | 0.55, 0.20 | two | statistic ICC |
| drift | 0.15, 0.05 | 0.75, 0.35 | two | residuals |

Generate four independent five-probe regions and one two-probe hold.
Assign a unit-normal effect and the corresponding one-sided upper or
two-sided probability to each synthetic probe. Generate four independent
blocks of four exchangeable unit-normal gene statistics, plus twelve
independent background statistics. Keep the last two as a fifth,
undersized test set. Each tested set sees all other measured genes as
its complement. This includes the other correlated sets. Draw sixteen
independent residual vectors with the same block structure in discovery.
Discard the residuals on the statistic-only row. Draw all random quantities
in the same order across rows.

## Comparisons and denominators

Run each pair under two common settings. First estimate both correlations
only in discovery and lock that configuration for replication. Then use generating
correlations separately in each cohort as a diagnostic comparator. Even
this comparator retains the test approximations and correlated background.
Apply the runner's full-family Benjamini–Hochberg adjustment at 0.05 to
each five-member family, including the hold. Verify the adjusted values
independently from the sorted raw probabilities. Keep the existing
transfer definition, including a nonzero shared direction for pathways.

Record raw and adjusted counts, holds, both estimates and their boundary
frequencies. For each family and cohort, measure the proportion of
independent pairs with any adjusted rejection. Under this complete null
the proportion estimates the false discovery rate. Separately count any
joint nominal or adjusted discovery and replication result in each pair.
Give two-sided 95% Wilson intervals across pairs for these proportions.
The intervals describe simulation error for individual cells. They do
not imply independence between cells or simultaneous coverage.
No threshold is fitted. Report every row and retain the scientific hold
regardless of the observed rates.

## Review addition before execution

For the drift row alone, add a third setting with the generating
discovery correlations held fixed in both cohorts. This distinguishes
a change in the assumed dependence from discovery estimation error.
For each pair of settings in a row, retain both discordant counts for
any adjusted rejection in replication. Compute the first proportion
minus the second and its paired Monte Carlo standard error from
the sample variance of the per-pair differences. Use no test of
differences across rows.

Under four independent, exactly uniform tests and one hold the analytic
any-rejection probability is 0.04. This is a reference calculation.
The simulated sets share backgrounds and the tests use approximations.
Joint transfer rates use all pairs as their denominator.
