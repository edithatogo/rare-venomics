# GSE92866: complete paired whole-blood expression benchmark during VIT

**N2 author report — 11 December 2026, Australia/Brisbane.** The frozen benchmark
completed on the trusted main revision. This report is a private draft for
independent N2 acceptance and release integration; it does not claim that the
results have already been published to Hugging Face.

## Main finding

The deposited whole-blood expression differences varied considerably across the
11 people with both a pre-VIT and a 12-month array. Among all 18,487 features,
18,477 had both positive and negative person differences. Only two features had
positive differences in all 11 people, and five had negative differences in all
11. Omitting at least one person reversed the mean's nonzero direction for 8,943
features. These are descriptions of the supplied measurements in the complete
paired deposit, without population tests or an estimate of treatment efficacy.[^run]

The median absolute feature mean was **0.03815 log2-RMA units**. The median range
of person differences was **0.73878**, and the median largest change in the mean
after omitting one person was **0.04231**, on the same scale. The latter median
exceeds the median absolute mean; this compares summaries across features and
does not assert that the omission shift exceeds the mean for every feature or
for a majority of features. The data support reporting person sensitivity
alongside the average difference.[^run]

The completed work is useful as a reproducibility and sensitivity benchmark.
It does not establish a new response mechanism, determine whether VIT prevented
an allergic reaction, or measure injury after natural envenomation.

## Question, units and measurement

The frozen question asks how consistent the observed prior-to-12-month expression
differences are across the complete source-reported people, and how sensitive
the complete-family summaries are to leaving out one person. The finite target
is these 11 paired people and their author-processed arrays. The 18,487 molecular
features do not constitute 18,487 independent biological replicates.[^n1]

The study description reports 12 paired participants. The deposited metadata
contain 11 complete pairs and one unmatched 12-month array. The missing baseline
and its reason remain unexplained; no twelfth pair was imputed. The other study
groups remain available in the source inventory but do not supply longitudinal
controls for this contrast.[^source]

| Source inventory | Arrays | Use in the benchmark |
| --- | ---: | --- |
| Complete pre-VIT and 12-month pairs | 22 | Eleven within-person differences per feature |
| Unmatched 12-month sample | 1 | Inventory only |
| Healthy controls | 12 | Inventory only |
| Samples after one month of VIT | 12 | Different people; inventory only |
| Beekeepers | 12 | Different people; inventory only |
| Total | 59 | Inventory covers 48 source-reported people |

The authors supplied RMA expression using the BrainArray Entrez custom
definition, version 20. Independent source qualification matched all 18,487
original feature keys to GPL22841. The consumer retained the literal keys and
author-normalised log2 values. It applied no new normalisation, expression
filter, imputation, symbol collapse, count transformation or raw-CEL
reprocessing.[^source][^n1]

For each feature, the primary summary is the equal-weight arithmetic mean of
the 11 within-person differences: the 12-month value minus the pre-VIT value.
A positive difference indicates higher deposited expression after 12 months;
a negative difference indicates lower expression. These are normalised
whole-blood expression measurements, not cell counts or a clinical benefit
scale. The fixed numerical-zero tolerance of 1e-12 is an arithmetic convention,
not a biological-relevance or clinical-equivalence threshold.[^n1]

## Complete-family results

All **18,487 features** produced one aggregate response row for the frozen
contrast, `after12months_minus_prior`. There were **zero feature exclusions**.
The complete table is `feature-response.csv`; `excluded-features.csv` preserves
the empty exclusion family and its schema. Their exact sizes and hashes appear
below. No top-gene list, enrichment analysis, significance threshold or additional
effect threshold was introduced.[^run]

| Frozen summary | Observed value |
| --- | ---: |
| Deposited features | 18,487 |
| Eligible features | 18,487 |
| Excluded features | 0 |
| Positive mean difference | 7,608 |
| Numerical-zero mean difference | 0 |
| Negative mean difference | 10,879 |
| All 11 person differences positive | 2 |
| All 11 person differences numerical zero | 0 |
| All 11 person differences negative | 5 |
| Both positive and negative person differences | 18,477 |
| Same direction category in every leave-one-person-out mean | 9,543 |
| Opposite nonzero direction after at least one omission | 8,943 |
| Median absolute feature mean | 0.0381506347722191 |
| Median within-feature person range | 0.7387771206288201 |
| Median maximum leave-one-person-out mean shift | 0.042309159147667544 |

The three mean-direction counts sum to 18,487. The person-agreement rows are not
an exhaustive partition: positive or negative values can occur together with
numerical-zero values without meeting either the all-11 agreement or the
mixed-positive-and-negative definition. Likewise, leave-one-out stability and
reversal are not complements. One feature moved into the numerical-zero
direction category after an omission without an opposite nonzero direction.
The independent reviewer confirmed this distinction; no row was discarded to
make the counts sum differently.[^oracle]

Every feature row retains the mean, median, minimum, maximum and range of person
differences; positive, zero and negative person counts; the minimum and maximum
leave-one-out mean; maximum absolute shift from the full mean; and the two
direction-sensitivity flags. The output is complete and contains no
person-labelled differences. The hosted run did not generate the optional
private difference table.[^run]

## Person sensitivity and null findings

Each leave-one-person-out mean uses ten people. It describes dependence on one
person's inclusion in this finite deposit. It is not a population confidence
interval, a resampled clinical trial or external validation. A nonzero sign
reversal can occur around a very small full mean, while a stable sign does not
establish a large or clinically important change. The reported average,
person-range and omission-shift summaries should therefore be read together.

The original study reported no statistically significant whole-blood
differential genes under its original tests and described cell-specific
findings. This benchmark neither repeats those hypothesis tests nor reconstructs
the cell-specific model. Its nonzero descriptive means do not contradict the
published null result. Equally, the small median absolute mean here does not
demonstrate clinical equivalence, absence of treatment benefit or VIT
failure.[^original]

No population p-values, FDR estimates, confidence intervals or pathway tests
were calculated. Numerical execution success and the large number of measured
features do not increase the biological denominator beyond the 11 observed
paired people.

## Technical and clinical limitations

All complete pairs share an instrument scan day within person. Five pairs were
scanned on 22 January 2015 and six on 29 January 2015. The paired design has
22 rows, 12 columns, rank 12 and residual degrees of freedom 10. Adding scan day
gives 13 columns but leaves rank 12, because scan day is nested within person;
the paired visit contrast remains estimable.[^batch]

This resolves the recorded scan-day relationship only. The post array was
scanned earlier in **9/11 pairs** and later in **2/11**, with post-minus-prior
gaps from -25.7833 to +6.4833 minutes. Collection dates, extraction, labelling and
hybridisation batches remain unrecovered. Scan timestamps are not substitutes
for those variables, and the observed order imbalance remains a possible
technical contribution.[^batch]

No paired blood-count measurements are available for adjustment in the public
deposit. Whole-blood differences can reflect cell mixture, changes within cells,
unmeasured processing or other longitudinal changes. The exact set of arrays
jointly normalised by the original authors is unspecified. Excluding the other
37 arrays from this downstream contrast does not remove their possible
contribution to upstream normalisation.[^n1]

There is no untreated longitudinal comparison. The contrast does not separate
VIT from elapsed time, assess sting tolerance or symptoms, or support a
cell-composition-adjusted or causal treatment interpretation. It is separate
from the project's neural-cell exposure benchmark, natural-envenomation
studies and inherited-susceptibility questions. No cross-study pooling or claim
of biological replication was introduced.

## N2 literature refresh and contribution

The post-execution refresh began after the hosted run completed. Five Europe PMC
queries completed, yielding **1, 1, 125, 0 and 1** records respectively for exact
accession, paired/reanalysis terms, broad VIT transcriptomics, accession plus
preprint source, and the original DOI. Four initial core-metadata requests timed
out; one bounded retry using smaller metadata succeeded for each. All failures
remain in `N2-searches.json`. The broad query returned the same 125 PMID/DOI
identifier pairs as N1. This is a metadata comparison, not a full-text review of
125 papers or evidence that the relevant literature is exhaustive.

Primary-source web searches and page/PDF checks reconfirmed the original
longitudinal work, the 2019 curated collection, the known published GSE92866
reuse and a separate 2024 prospective VIT RNA-seq cohort.[^original][^collection][^reuse][^related]
The refresh also identified and inspected a Research Square preprint posted on
16 January 2024, DOI **10.21203/rs.3.rs-3846482/v1**, which explicitly reanalyses
GSE92866. It overlaps the later inflammasome publication in authors and study
content, but a formal version link was not verified; it is recorded as
overlapping prior reuse, not an independent cohort. Its own Methods and Results
give different comparison-group sizes, which do not replace the source-bound
11-pair denominator used here.[^preprint]

The zero-hit exact-accession preprint query therefore missed an observed
preprint. Accession indexing alone is insufficient. Direct opens of the original
PubMed/publisher pages and reuse PDFs also encountered browser checks or access
errors; current primary search evidence, earlier N1 inspection and the successful
preprint PDF inspection are distinguished in the refresh receipt. There is no
claim of first reuse or absence of relevant preprints.

The separate early-VIT multiomics source **GSE240503 / PRJNA1003930**, associated
with DOI **10.1038/s41467-024-54684-2**, was also identified in primary GEO
search evidence. Its Th2-cell RNA-seq, timing and comparator structure differ
from this whole-blood one-year benchmark. It is related source context for future
qualification; no new dataset was analysed, merged or admitted as validation in
this result.[^newsource]

**Author N2 disposition: retain as a supporting reproducibility and sensitivity
benchmark.** The actual contribution is an auditable complete family, the
observed paired denominator, source/platform/scan-day qualification and a clear
account of person dependence. Original longitudinal analysis and later reuse
already exist, while the present finite sample and unresolved processing and
composition prevent stronger mechanistic or efficacy claims. The result does
not justify a standalone-paper promise. Any combined manuscript and provisional
journal fit remain separate decisions after the independent N2 assessment.

## Execution, independent verification and exact artifacts

The trusted hosted workflow ran on main
`768335fe6474e935ce1ab3e185dafd4bc4c64a6f`, after successful main Strict CI
with 44/44 checks. The workload exited zero, took **3.121574 seconds**, and
recorded a maximum child peak resident set of **307,052,544 bytes**. This is the
consumer workload duration and maximum child peak RSS, not the whole workflow
duration or summed memory.[^run]

The independent reviewer checked all 18,487 features without importing the
production implementation: 147,896 exact-source numerical comparisons,
147,896 comparisons against the once-rounded target, 92,435 discrete fields
and every aggregate. The maximum error against exact source-decimal arithmetic
was **1e-15**, below the frozen **1e-12** bound. All checks passed, with no
direction-boundary-near features, no feature exclusions and no public
person-labelled payload.[^oracle]

| Execution identity | Value |
| --- | --- |
| Frozen N0/N1 anchor | `de6fec78eaeb24da8d2e4dc916df235b82d74ff3` |
| Receiving main | `768335fe6474e935ce1ab3e185dafd4bc4c64a6f` |
| N1 SHA256 | `d4fc5acc031f62c3a8b6831634b70db156bc9ea3e1f1085e741d472f3af95d0a` |
| Consumer SHA256 | `87019c23d0ba0895b30438a94a2a99d63c5321bcd89b5d840080412505f96b60` |
| Source Hub revision | `5d6bc611a16e39b061c670f60611a05a3b187afe` |
| Strict run | [48780946121](https://github.com/edithatogo/rare-venomics/actions/runs/48780946121) |
| VIT run | [48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213) |
| Workflow started | 11 December 2026, 22:17:21 AEST / 12:17:21 UTC |
| Successful run updated | 11 December 2026, 22:22:40 AEST / 12:22:40 UTC |
| Authenticated artifact | 1,383,365 bytes; ZIP CRC passed |
| Artifact SHA256 | `a9522dbdd85fb773e60a604739205776b80971632e07555460d964762261a743` |

| Complete output | Bytes | SHA256 |
| --- | ---: | --- |
| `feature-response.csv` — 18,487 rows | 3,738,047 | `a8880524e1ab82aa7c47324e62f8702307be7a2b4c531a33b429b9403480c9a1` |
| `excluded-features.csv` — zero rows | 19 | `50afe534fa56f73b3055806c7616deb22d74d05657674cae4a22ae7190dc5b9d` |
| `receipt.json` | 2,828 | `990234485e9f17de0ebdcbf9501d391292dcd4f862e04c3a9427c345ff5661d1` |
| `execution.json` | 2,173 | `61569b4eb88febb5dd79bf879bfdc03665c8ce4e4cf31d29645b1f6bb087b656` |

The author independently checked ZIP integrity, these output hashes, the exact
row/key family, finite values, the fixed contrast, zero exclusions and absence
of participant fields. The author did not calculate new effects or select a
feature subset. The independent numerical oracle and the author receiving
checks are separate receipts. No execution deviation is observed for this
run; earlier source and engineering failures remain in their original records.
Independent final N2 acceptance, release integration and immutable Hub
readback remain separate from the successful computation.

## Evidence

[^run]: Authenticated [hosted VIT run](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213),
    `receipt.json` and `execution.json`, with exact hashes above. Local author
    receiving record: `artifact-receiving.json`.

[^n1]: [Frozen N1](https://github.com/edithatogo/rare-venomics/blob/de6fec78eaeb24da8d2e4dc916df235b82d74ff3/research/analyses/venomics-vit-pilot-2026-12-11/t06/n1.json).

[^source]: [GSE92866](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866)
    and the [received matrix/platform qualification](https://github.com/edithatogo/rare-venomics/blob/768335fe6474e935ce1ab3e185dafd4bc4c64a6f/research/qualification/venomics-curation-2026-12-11/t06/GSE92866-matrix-platform-qualification.json).

[^batch]: [Received raw-CEL scan qualification](https://github.com/edithatogo/rare-venomics/blob/768335fe6474e935ce1ab3e185dafd4bc4c64a6f/research/qualification/venomics-curation-2026-12-11/t06/GSE92866-batch-qualification.json).

[^oracle]: Independent full-family oracle receipt,
    SHA256 `830a6dbba7d39b5f6c97c9073b323c99f929a76bf4e8b2ca9583060ad4246df6`.
    The receiving reviewer owns this receipt; it is not the author's effect
    calculation.

[^original]: Original study, [DOI 10.1016/j.imlet.2018.10.005](https://doi.org/10.1016/j.imlet.2018.10.005),
    [PMID 30312636](https://pubmed.ncbi.nlm.nih.gov/30312636/).
    Primary abstract and publisher preview support the original-study summary;
    the full publisher article was not obtained.

[^collection]: Curated collection, [DOI 10.1093/database/baz066](https://doi.org/10.1093/database/baz066).

[^reuse]: Published GSE92866 reuse, [DOI 10.5935/2526-5393.20230086](https://doi.org/10.5935/2526-5393.20230086),
    [publisher PDF](https://aaai-asbai.org.br/imageBank/pdf/v8n2a06.pdf).

[^related]: Separate prospective study, [DOI 10.3390/ijms25063499](https://www.mdpi.com/1422-0067/25/6/3499).

[^preprint]: Yamada and colleagues, Research Square preprint,
    [DOI 10.21203/rs.3.rs-3846482/v1](https://doi.org/10.21203/rs.3.rs-3846482/v1),
    posted 16 January 2024. Explicit GSE92866 reuse appears in its Methods and
    Results; this preprint is not an independent validation cohort.

[^newsource]: [GSE240503](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503),
    [PRJNA1003930](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1003930), associated
    with [DOI 10.1038/s41467-024-54684-2](https://doi.org/10.1038/s41467-024-54684-2).
