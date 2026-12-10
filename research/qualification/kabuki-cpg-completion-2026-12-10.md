# Kabuki first-stage CpG discovery and replication completed

**The frozen CpG analyses are complete.** All three designs and both observation
families were estimated separately in discovery and replication: 12 inference
cells. All serialized results passed independent numerical receiving, all three
E3 consumers passed independent summary receiving, and each scientific analysis
has a result-specific N2 review. The [aggregate receipt](kabuki-cpg-completion-2026-12-10.json)
binds the actual execution, receiving and N2 evidence. This is completion of the
[frozen first-stage CpG protocol](first-science-2026-12-10/protocol.md), not the
wider regional/pathway programme or a clinical classifier.

## Main result

The primary sex/chip-adjusted effects transfer strongly in direction between the
source cohorts. Of 283 discovery-selected CpGs in the complete-observation
family, 280 were eligible in replication and 267 had the same direction. There
were 191 concordant selected-family BH results and one statistically supported
opposite direction. The missingness family gives a similar result. Both
position-adjusted discovery models selected no CpGs at the frozen cutoff, so
selection robustness across the prespecified designs is not established.

### Full inference families

All cells start from the same 408,966 candidate CpGs. Held features remain in
the preserved audit, with disjoint combinations of failed observation, fixed
rank and residual-degree-of-freedom rules. No imputation or outcome-driven
exclusion was introduced. The values below are whole-family BH counts within
each study/design/observation cell; replication counts in this table are not
counts of replicated discovery-selected CpGs.

In the table, D means discovery and R means replication. The BH columns count
whole-family adjusted values at most 0.05. The ≥80% observation family requires
at least 80% valid observations in each arm.

| Design | Observations | D tested | D BH | R tested | R BH |
| --- | --- | ---: | ---: | ---: | ---: |
| Sex + chip | Complete | 385,605 | 283 | 397,004 | 385 |
| Sex + chip | ≥80% per arm | 401,271 | 272 | 403,830 | 374 |
| Sex + chip + row | Complete | 385,605 | 0 | 397,004 | 22 |
| Sex + chip + row | ≥80% per arm | 400,579 | 0 | 403,652 | 21 |
| Sex + chip + row + column | Complete | 385,605 | 0 | 397,004 | 2 |
| Sex + chip + row + column | ≥80% per arm | 400,579 | 0 | 403,188 | 2 |

### Frozen primary-model transfer

The discovery-selected-family correction below uses every replication-eligible
member of the frozen discovery selection. It retains discordant results and
results that do not reach statistical significance. It is distinct from
adjustment across the entire replication family.

| Result | Complete observations | At least 80% valid per arm |
| --- | ---: | ---: |
| Discovery-selected CpGs | 283 | 272 |
| Replication-eligible / unavailable | 280 / 3 | 271 / 1 |
| Same / opposite point-estimate direction | 267 / 13 | 260 / 11 |
| Zero-effect pairs | 0 | 0 |
| Same-direction proportion | 95.4% | 95.9% |
| Pearson correlation, descriptive | 0.904 | 0.888 |
| Spearman correlation, descriptive | 0.882 | 0.870 |
| Selected-family BH ≤ 0.05, same direction | 191 | 186 |
| Selected-family BH ≤ 0.05, opposite direction | 1 | 1 |
| Replication-wide BH ≤ 0.05, selected, same direction | 41 | 39 |
| Replication-wide BH ≤ 0.05, selected, opposite direction | 0 | 0 |

The one supported reversal is the same CpG in the two dependent observation
families, not two independent reversals. The other 12 and 10 opposite-sign
replication estimates have nominal intervals crossing zero. No correlation
p-value or independent-CpG confidence interval was calculated. All four
position-adjusted discovery selections are explicitly empty: their E3 status
is **no selected-family test**, with undefined direction agreement and
correlation. Whole-replication-family hits do not retroactively create a
discovery selection.

## Interpretation and N2

The contribution is a transparent conditional effect-transport benchmark.
Median absolute effects among the eligible frozen primary selections are
smaller in replication: approximately 1.110 to 0.643 M in the complete family
and 1.131 to 0.651 M in the missingness family. Discovery selection can inflate
the initial magnitudes; this descriptive difference is not a new attenuation
test or proof of failed transport. Feature-wise intervals remain in the private
paired and full-family tables.

Position adjustment changes the conditional model and reduces full-design
residual degrees of freedom from 15 to 10 and 9 in discovery, and from 12 to 7
and 6 in replication. Wider uncertainty and lack of selection under those
models do not prove absence of an association or identify a particular
confounder. The primary designation, models, cutoffs and selections remain
unchanged.

Current N2 searches retain substantial prior reuse, including
[Cuvertino et al.](https://doi.org/10.1093/bib/bbae667), which used both selected
accessions, and [Husson et al.](https://doi.org/10.1038/s41431-023-01474-x), which
already evaluated effect-size reproducibility. No first-replication, new
classifier, new pathway or diagnostic-performance claim follows. The N2
decision is **benchmark**, with no standalone manuscript or journal submission
promised. Age and cell-composition confounding, small groups, retained assay
flags, incomplete staining evidence, and unverified genetic unrelatedness
remain material limits. Separate recruitment/no known overlap remains the
accepted source-supported evidence tier.

## Execution and numerical receiving

Actual execution used protected source `fc490de0f6a4613c6054d0c229c7210fb85914f9`
and the newly received private runtime, retaining R 4.5.2 / limma 3.66.0 and the
original scientific freeze at 07:25:28 UTC on 10 December. Technical relocation
was independently received before execution. The primary technical replay
matched both original full numerical tables, audit, session and both selected
lists byte for byte. All six discovery cells and lists were independently
accepted before any replication fit.

Independent receiving retained the original absolute bounds: 1e-10 for fits
and 1e-12 for arithmetic. Maximum reported discrepancies across all 12 cells
were 3.864e-14 for effects, 1.066e-14 for ordinary SE, 7.106e-15 for intervals,
7.772e-16 for probabilities, zero for residual df and zero for whole-family BH.
This checks ordinary fitting and serialized moderated-result arithmetic;
empirical-Bayes priors were not independently reestimated. The qualified native
reference supplies moderation evidence.

All six native runs exited successfully, with observed native elapsed times
85.4–101.2 seconds and native peak RSS approximately 830–991 MiB. These are
individual run measurements, not a controlled performance comparison. Prior
failed attempts and their unknown partial-fit states remain preserved.

This public record contains aggregate evidence and hashes. Individual inputs,
assay identifiers, covariates, M matrices and per-CpG effect tables are not
included. Full outputs, paired tables, disjoint exclusion audits, exact
receiving records and N2 evidence are retained privately. The dependency graph
continues to track the broader T02 programme as in progress; regional/pathway,
new-cohort, cross-platform and clinical extensions require their own prospective
scope and receiving.
