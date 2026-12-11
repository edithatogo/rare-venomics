# Independent N2 review: GSE92866

**Decision: accepted after execution, as a supporting reproducibility and sensitivity benchmark.**
Reviewed on 11 December 2026 (Australia/Brisbane) by the separate read-only
`/root/review_vit` context, covering R02/R03/R04/R05. This is one independent
agent covering four roles, not four human specialists or journal peer review.

The accepted target is the complete family of **18,487 features in 11 source-reported
paired people**, using the frozen after-12-months minus prior-VIT contrast on the
authors' supplied log2-RMA values. The exact author report and search receipts
were read and received; their hashes are bound in `n2-independent-review.json`.

## Complete verification

The independent checker imported no production implementation. It rebuilt the
source pairs from original metadata and streamed the original matrix, using exact
rational arithmetic for all summaries. It checked **147,896 fields against exact
source-decimal calculations**, another **147,896 against once-rounded differences**,
**92,435 discrete fields**, every aggregate, every source key and the empty exclusion
family. The maximum source-exact error was **1e-15**, below the frozen **1e-12** bound.
All checks passed; no feature lies within the checker's stated 1e-15 proximity to
the numerical-direction threshold. That threshold is arithmetic, not a clinical
relevance or equivalence boundary.

The authentic artifact's ZIP size/hash, CRC and extracted bytes were independently
checked. Actual source/code/N1 bindings and successful Strict/consumer receipts
agree. The integrator and the separate receiving reviewer supplied the external
hosted-run authentication; this review does not represent that API inspection as
its own. The public artifact contains no person-labelled differences or scan map.

## What the descriptive result supports

| Frozen aggregate | Verified result |
| --- | ---: |
| Complete features / excluded features | 18,487 / 0 |
| Negative / numerical-zero / positive mean | 10,879 / 0 / 7,608 |
| Both positive and negative person differences | 18,477 |
| All eleven negative / zero / positive | 5 / 0 / 2 |
| Leave-one-person-out sign stable | 9,543 |
| Leave-one-person-out opposite nonzero direction | 8,943 |
| Median absolute feature mean | 0.0381506347722191 |
| Median person range | 0.7387771206288201 |
| Median maximum omission shift | 0.042309159147667544 |

Location/range/shift values are log2-RMA difference units. Person-direction
agreement categories are not an exhaustive partition. Likewise, omission stability
and reversal are not complements: one feature enters the numerical-zero category
after an omission without reversing to the opposite nonzero sign. No feature was
dropped to make these categories add differently.

The complete measurements show substantial between-person heterogeneity and
sensitivity of many mean directions to one person's inclusion. These are finite
descriptions. A tiny mean can reverse direction, and a stable direction need not
be large or clinically meaningful. Comparing medians across features does not
make a claim about the relationship within every feature. The author report
preserves these distinctions and correctly separates these summaries from the
original paper's hypothesis-testing null.

## Limits that remain

The study describes 12 pairs, while the original deposit supports 11 complete
pairs and one unmatched post array. No missing baseline or reason is invented.
The remaining 37 arrays do not become untreated longitudinal controls. The
features do not increase the biological denominator beyond eleven people.

Same-day scanning is established within every complete pair; scan day is nested
in person. The 22-row, 12-column paired design has rank 12 and residual df 10.
Adding day gives 13 columns and unchanged rank. This qualification resolves only
the recorded day structure. Post arrays were scanned earlier in nine pairs and
later in two; extraction, labelling, hybridisation and collection allocations
remain incomplete. All paired blood-count values are missing. The exact author
joint-normalisation family is unspecified.

The strongest alternative explanation remains elapsed-time changes in blood-cell
mixture or processing, including scan order. No new raw-intensity QC or
normalisation was performed. No population uncertainty, cell-specific response,
causal efficacy, clinical equivalence, natural-envenomation injury or inherited
susceptibility is admitted. The exact author's benchmark-only interpretation is
accepted with those stronger claims held.

## Fresh prior-use and source review

Independent PubMed searches retrieved all **19 records** returned by the stated
topic query across two pages, plus exact primary records and an expanded early-AIT
title query. The exact-accession PubMed search returned zero even though original
and reused studies are known. The author's five Europe PMC query responses were
also independently received: their source hashes/counts match the report, and the
125-record broad query has the same complete identifier tuples as N1. This does
not amount to full-text review of all 125 records or an exhaustive search.

The original [2018 paired analysis](https://doi.org/10.1016/j.imlet.2018.10.005),
[2019 collection](https://doi.org/10.1093/database/baz066) and
[2024 published reuse](https://doi.org/10.5935/2526-5393.20230086-en) precede this
benchmark. A [Research Square preprint](https://doi.org/10.21203/rs.3.rs-3846482/v1),
posted 16 January 2024, explicitly reuses GSE92866 and was directly inspected.
Its Methods and Results give different comparison sizes. It overlaps the later
inflammasome publication, but formal version linkage is unverified; neither is
independent replication. The zero accession-preprint query missed this observed
preprint. The original full publisher article and some fresh direct page/PDF
opens remain unavailable; successful and failed routes are recorded separately.

A [separate 2024 VIT RNA-seq study](https://doi.org/10.3390/ijms25063499) has different
visits and clinical endpoints. Another source,
[GSE240503 / PRJNA1003930](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1003930),
is linked to [early-AIT multiomics](https://doi.org/10.1038/s41467-024-54684-2).
Its original GEO text record and publication identifiers were received. It is a
separate acquisition candidate with sorted Th2 RNA-seq and longitudinal comparators;
its donor/assay units, measurement and batch structure still require qualification.
It was not analysed or merged into this result. These N2 retrieval additions
predate the frozen plan; the historical N1 remains unchanged.

The achieved contribution is an auditable complete descriptive family with
source-verified units and person sensitivity. No first-reuse, novel-mechanism,
independent-validation or standalone-paper claim is justified. Retain this as a
supporting benchmark within possible combined reproducibility work.

## Execution and receiving identities

| Identity | Binding |
| --- | --- |
| Receiving main | `768335fe6474e935ce1ab3e185dafd4bc4c64a6f` |
| N1 anchor | `de6fec78eaeb24da8d2e4dc916df235b82d74ff3` |
| N1 SHA256 | `d4fc5acc031f62c3a8b6831634b70db156bc9ea3e1f1085e741d472f3af95d0a` |
| Consumer SHA256 | `87019c23d0ba0895b30438a94a2a99d63c5321bcd89b5d840080412505f96b60` |
| Artifact SHA256 | `a9522dbdd85fb773e60a604739205776b80971632e07555460d964762261a743` |
| Independent full-family receipt SHA256 | `830a6dbba7d39b5f6c97c9073b323c99f929a76bf4e8b2ca9583060ad4246df6` |
| Hosted run | [48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213) |
| Actual main Strict | [48780946121](https://github.com/edithatogo/rare-venomics/actions/runs/48780946121) |

The actual workload elapsed time was **3.121574 seconds**, with maximum child
peak RSS **307,052,544 bytes**. These describe the reported wrapper workload and
child peak, not entire workflow duration or summed memory. Retain the bounded
standard-library numerical consumer: the observed workload and verified accuracy
do not justify a new framework or speculative statistical port.

No scientific blocker remains for these exact descriptive outputs and the exact
author N2 report. Release integration, the existing trusted publisher and
immutable remote readback remain the integrator's delivery steps. This receipt
does not claim those steps have already completed.
