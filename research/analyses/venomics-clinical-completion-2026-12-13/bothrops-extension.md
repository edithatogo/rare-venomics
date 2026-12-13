# Bothrops: completed four-endpoint extension

The existing 14 source-linked venom–clinical pairs now have a complete
additional family of **52 comparisons**: 13 protein groups against local bleeding,
ecchymosis, oedema grade and the recorded complication row. No comparison passes
Holm adjustment over the 52-test family. All adjusted probabilities are 1.0.
The combined 65-test sensitivity, incorporating the previous 13 comparisons,
also has no adjusted finding. These are secondary calculations on the original
study, not another cohort or an independent replication.

## Sources, selection and freeze

The source is [Moura-da-Silva et al., 2020](https://doi.org/10.1371/journal.pntd.0008299).
The actual article XML, metadata and two source workbooks were received and
verified against the existing manifest. The 14 pairs are the source-selected
subset of 32 patients who brought the culprit snake to the hospital, after
16 late presentations and two dry bites were
excluded. Technical replicates and the captive control do not add biological
pairs. Their original selection and measurement limitations remain.

The [specification](bothrops-specification.json), independent prospective review
and [N1 freeze](bothrops-n1.json) preceded the actual run. The freeze binds source
bytes, endpoint coding, the complete family, code and helper implementations.
The [original executed result](bothrops-results.json) is unchanged; its
`executed_pending_independent_review` status records the execution-time state.
The later [independent reconstruction](bothrops-result-review.json) accepts those
exact result bytes. No historical result or freeze was overwritten.

Binary endpoints use exact two-sided conditional rank comparisons, preserving
ties. Oedema uses the frozen ordinal rank-covariance statistic and all 20,020
allocations of the observed 3/9/2 grade counts. Constant ordinal features retain
an undefined effect and probability 1 in the multiplicity family. Exact
probabilities are retained as integer extreme/total allocation counts. The
complication outcome is the declared coding of any source literal other than
`0` in the recorded complication row; it is not a newly validated composite or
a claim to reproduce an unspecified original coding convention.

## Complete results and sensitivity

The [52-row table](bothrops-complete-family.csv) contains every primary
comparison, adjusted result and sensitivity summary. The following minimum
unadjusted probabilities describe that complete family; they are not selected
discoveries. Each group shown has the lowest raw probability for that
endpoint. Effects are rank-biserial for binary endpoints and rank correlation
for oedema grade; Holm52 adjusts across all 52 comparisons.

| Endpoint | Group | Effect | Exact raw probability | Holm52 |
| --- | --- | ---: | ---: | ---: |
| Local bleeding | CRISP | −0.542 | 324/3,003 = 0.1079 | 1.0 |
| Ecchymosis | SVMP-II | +0.636 | 46/364 = 0.1264 | 1.0 |
| Oedema grade | PLA2 | −0.612 | 402/20,020 = 0.0201 | 1.0 |
| Recorded complication | SVSP | +0.689 | 84/2,002 = 0.0420 | 1.0 |

All 52 alternate-representation effects and all 728 leave-one-pair effects were
computed. Nineteen of the 52 comparisons have at least one sign reversal when
a pair is omitted: there are 47 reversal events across the 728 dependent
omissions. Ten comparisons change sign under the alternative spectral
representation. These counts measure fragility of the estimates, not the
number of independent replications or the probability that an association is
false. The table counts comparisons with at least one omission reversal,
individual reversal events and comparisons with a representation sign change.

| Endpoint | Omission reversal | Reversal events | Representation change |
| --- | ---: | ---: | ---: |
| Local bleeding | 3/13 | 10/182 | 1/13 |
| Ecchymosis | 6/13 | 9/182 | 3/13 |
| Oedema grade | 7/13 | 19/182 | 3/13 |
| Recorded complication | 3/13 | 9/182 | 3/13 |
| Complete family | 19/52 | 47/728 | 10/52 |

All six endpoint-overlap tables are retained. Endpoint overlap, the shared 14
pairs and correlated compositional protein measures prevent treating these as
independent experiments. Measured extracted venom is not established as the
delivered venom dose. No causal mechanism, treatment effect or clinical
prediction rule is inferred. Absence of an adjusted finding is not evidence
that clinically relevant biological associations do not exist.

## Independent numerical review

A separate review reconstructed the original XML/XLSX data and calculations
without importing production modules. It used direct pairwise ordering and
wins/losses, lexicographic multiset permutations and independent Holm
calculation. It reproduced all 52 exact allocation counts, all 52 primary Holm
values, all 65 combined sensitivity values, all 52 alternate effects, all 728
omission effects and all six endpoint-overlap tables. The maximum floating
difference was 5.55 × 10⁻¹⁷ against a declared absolute tolerance of 10⁻¹⁴.
Source literals, ordered omission outputs and the independent oracle are
preserved privately; public outputs omit individual case identifiers.

## Novelty and expansion beyond fourteen pairs

The original paper already analysed the clinical domains in Tables 3 and 4 and
Supplement S3. The defensible contribution is the complete, reproducible
secondary family and its sensitivity to multiplicity, individual cases and
measurement representation. It is not an established new biological finding.
The [novelty and expansion review](novelty-and-expansion.md) records the primary
literature search and limits of the priority claim.

The larger Bothrops morphology study is a separate candidate. Its abstract and
supplement report 248 observations, while its article body and Table 1 report
247. Actual downloaded supplements contain aggregate morphometrics and tree
rules, with no individual venom proteomes or participant crosswalk. Its site
and period overlap the proteomic study, so overlap is possible but unverified.
It supplies **zero additional admitted proteomic pairs**. The unsent
[data-request draft](data-request-draft.md) identifies the individual data,
denominator reconciliation and overlap evidence that would support further
work. Separate host-response, pooled-venom and morphology datasets are not
combined with the 14-pair proteomic matrix.
