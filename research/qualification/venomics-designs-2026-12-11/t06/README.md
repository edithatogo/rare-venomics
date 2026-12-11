# T06 response-design qualification

**11 December 2026 — design and source qualification; no expression fit.**

The selected next question is a **finite-deposit, donor-matched response
robustness benchmark in GSE287744**. Its 24 libraries represent four reported
human donors, each represented in all six recorded condition/time cells. This
supports the specified within-donor comparisons. It does not supply 24 people,
independent cultured replicates within a donor/cell, natural envenomation,
inherited susceptibility, or a clinical treatment comparison.

The executable [audit](qualify_designs.py) reverified all 14 original file
identities against the received release and matched every measurement column to
GEO metadata. It reused the existing exact rational `post_qc_design.rank`
function. Its [aggregate receipt](design-qualification.json) contains the
actual checks; sample-level design tables remain outside Git. The previous
VenomSeq protocol remains unchanged.

## 1. Biological units and the four candidate designs

1. Deposit: GSE287744

   Observed measurement units: 24 libraries; 53,826 unique feature keys

   Biological interpretation: Four source-reported MAFS donors; six recorded
   condition/time cells per donor, with one deposited library per cell

   Actual design audit: Six cell indicators plus three donor indicators: 24
   rows, 9 columns, rank 9, residual df 15; all four matched exposure–vehicle
   contrasts estimable

   Decision: Select the bounded descriptive donor-response benchmark

2. Deposit: GSE248215

   Observed measurement units: 20 assays; 760 unique source feature keys

   Biological interpretation: Source Methods describe distinct sacrificed
   mice, three per exposed cell; deposited controls number two

   Actual design audit: Seven groups, rank 7, residual df 13

   Decision: Secondary targeted-panel benchmark; resolve platform/code-set,
   control loss and assay QC for stronger claims

3. Deposit: GSE334138

   Observed measurement units: 16 libraries; 51,826 unique feature keys

   Biological interpretation: Four deposited libraries per group; relationship
   to the reported ten animals per group remains unresolved

   Actual design audit: Group plus observed collection date: 6 columns, rank
   4; all exposure–control contrasts not estimable after date adjustment

   Decision: Hold the proposed adjusted injury contrast

4. Deposit: GSE92866

   Observed measurement units: 59 arrays; 18,487 unique feature keys

   Biological interpretation: 48 reported participant IDs, including 11
   complete pre/12-month pairs and one unmatched 12-month sample

   Actual design audit: Paired subset: 22 rows, 12 columns, rank 12, residual
   df 10; after-minus-prior estimable

   Decision: Valid separate allergy/immunotherapy descriptive question;
   reserve as secondary

Rank and residual degrees of freedom describe the declared matrix. They do not
establish independence, randomisation, valid standard errors, adequate power,
or a qualified expression method. In particular, the neural-cell model's 15
residual degrees of freedom do not turn its four donors into 15 or 24 independent
biological replicates. A single matched contrast has only four donor
differences; a conventional paired test would have 3 df **if** independent donor
errors were justified. No such test was run or admitted here.

## 2. Selected GSE287744 question and source interpretation

**Question:** Within these four deposited donor-derived cell lines, how
consistent are the observed expression differences between each recorded
exposure condition and its same-donor, same-time vehicle, and how sensitive are
the summaries to leaving out one donor?

The original [study](https://doi.org/10.3390/biom15030381), Methods 2.1 and
2.3–2.5, identifies four different MAFS individuals, bulk stranded mRNA
sequencing on NovaSeq 6000, hg38/RefSeq mapping and StrandNGS v4.1. GEO titles
provide a complete four-donor by three-condition by two-time crosswalk, with
one library per cell and an exact match to all count headers. The ENA public
run table independently maps 24 distinct runs, experiments and BioSamples to
those 24 GSM records, all on the stated instrument with paired reads.

Distinct run or BioSample accessions are technical provenance, not extra
donors. The paper's MAFS/SAFHS provenance does not establish that these four
people are unrelated. No individual relatedness, culture-plate, extraction,
library-preparation or sequencing-lane batch allocation is provided in the
inspected sources. The ENA public-release date is not a culture or sequencing
batch date. An attempted broader ENA XML request timed out and contributes no
batch evidence.

### Fractional values are a method-specific issue

The file named `rawcounts` contains **339,901 fractional entries among
1,291,824 values**. All entries are finite and nonnegative. There are 29,834
all-zero feature rows. The 53,826 primary Entrez-labelled keys are unique,
whereas the symbol column has 53,701 distinct values; symbols must not replace
the source keys or cause silent row collapse.

Official [Strand NGS documentation](https://www.strand-ngs.com/FAQ) describes
allocation of multimapping reads across genes. Its
[reference manual](https://www.strand-ngs.com/sites/default/files/private/manual/AvadisNGS-Reference-manual-v1.5.pdf)
distinguishes raw quantified counts from normalized counts and log-transformed
signal values. These facts make fractional read-equivalent quantities
consistent with the declared quantifier; the exact v4.1 allocation settings are
not recovered. They are **not evidence that the deposited file is corrupt**,
and they do not prohibit all continuous response methods. Conversely, neither
the filename nor vendor documentation proves that every unreported setting was
used in this study.

Preserve the decimals unchanged. An integer-count-only likelihood cannot be
used unchanged, and rounding is not a repair. A continuous, log-relative
abundance summary can accept these nonnegative source-quantified values under
its stated scale assumptions. A later voom/mean–variance analysis would need its
own actual expression export, weighting and numerical qualification; numerical
acceptance from a methylation workload cannot be substituted.

### Prospective analysis contract — not N1-frozen

The primary unit is the source-reported donor. The finite target is these four
donors and this deposited experiment. Keep the four recorded exposure–vehicle
comparisons separate: each of two exposure labels at each of two times. No
cross-dose potency ranking, optimisation, new perturbation or mechanistic
prediction is proposed.

For a bounded descriptive implementation, define the source-scale total
`L_j = sum_g a_gj` over all deposited feature rows, retain the original decimals,
and use `z_gj = log2(1 + 10^6 a_gj / L_j)`. This is a relative-abundance transform
of source-quantified values, not an assertion of absolute molecules, a raw-read
recount, or the authors' original normalization. Before implementation, freeze
one expression-only inclusion rule, provisionally at least one relative unit
per million in at least four assays, applied identically to all four contrasts.
Do not select features by an observed response or a desired pathway result.

For each donor, subtract the matched vehicle value from the corresponding
exposure value. Preserve all four donor differences per feature and comparison.
Report their equal-weight mean, median, range and four leave-one-donor-out
means; these are finite-sample descriptive quantities. Report the complete
eligible feature family and all four comparisons, including zero, discordant,
undefined and failed cells. Do not supply population confidence intervals,
independent-donor p-values, prediction performance or pathway causality from
this first benchmark. If inferential testing becomes a later objective,
explicitly qualify the donor/family covariance assumptions and multiplicity
family first.

The complete categorical matrix is `0 + condition_time + donor`, using six
condition/time cells and three donor indicators. All four contrasts lie in its
row space. Each leave-one-donor-out matrix has 18 rows, 8 columns, rank 8 and
10 residual df. The algebraic audit also constructed a **hypothetical** batch
exactly aligned with condition. In that counterexample the 15-column matrix
has rank 9 and all four isolated condition contrasts are non-estimable. This is
a sensitivity demonstration, not an invented observed batch.

Unknown batch therefore remains a limitation on causal attribution and
population inference; it need not block the explicitly finite-deposit
descriptive question. No batch correction, imputation or synthetic allocation
is allowed. The next admission requires independent source/design review,
qualification of the exact continuous consumer, a current N1 search/freeze and
the eligible execution receipt. This package performed none of the four
expression comparisons.

## 3. Other candidates: specific corrections and limits

### GSE248215: mouse experiment, incompatible platform label

The [paper](https://doi.org/10.3390/biom14030278), Methods 2.2–2.5, and GSM
records identify mouse muscle and a Mouse Fibrosis V2 panel. The fresh
[GPL31258 record](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GPL31258)
instead names a human panel and `Homo sapiens`. The source table contains mouse
GeneIDs; for example, [11303 is mouse Abca1](https://www.ncbi.nlm.nih.gov/gene/11303).
Thus the host interpretation is mouse, and using the linked human GPL annotation
as if it were validated would be wrong. The literal conflicting record is
retained; a correct complete probe/code-set mapping is still needed for
annotation-dependent analysis.

The raw count table has 760 unique source names and positive integers. Nine
`GeneID` cells are `NA`; use source feature keys, preserve their annotation
uncertainty and do not collapse the nine rows. The normalized export has ten
trailing columns that are empty throughout and **four finite negative values**.
It is a continuous normalized export, not an additional raw-count object. Its
precise transformation must be respected before reuse.

The Methods describe 21 tissue blocks, whereas only 20 assays appear in the
deposit, including two controls. Do not invent or impute a third control or its
exclusion reason. Repeated A/B/C labels at different harvest times do not mark
longitudinal sampling of the same living mouse: tissue collection was terminal.
Sex, cage, cartridge/lane and control-time allocations are not recovered.
Given 12-sample cartridges and 20 assays, the absent cartridge crosswalk matters.
The 760-row exports lack the full positive/negative/housekeeping control
measurements needed to independently repeat the stated NanoString QC and
normalization. A same-time contrast between the two deposited exposure pools
could be a later narrow benchmark; it would not estimate general venom-species
differences from independently sampled venomous animals.

### GSE334138: observed confounding and inconsistent processing provenance

Exposure samples were collected on 25 or 26 June 2025, while all controls were
collected on 28 June. When collection date is included, all exposure–control
contrasts are non-estimable. The 16-by-6 design has rank 4; adding a batch term
does not solve this. Time of day also varies with exposure time.

There is a separate source discrepancy. GEO describes small-RNA preparation
language and CLC Genomics Workbench processing, whereas the
[published Methods 2.3 and 2.6](https://doi.org/10.1371/journal.pntd.0014495)
describe poly-A mRNA, HISAT2 and featureCounts, and ten mice per group. The
deposit has four libraries per group without the ten-animal-to-library selection
or pooling map. Keep the two integer-count/TPM matrices as original evidence;
do not assert that their full preprocessing or independent animal denominators
have been resolved. The affected causal/adjusted comparison stays held.

### GSE92866: a real paired subset, a different human question

The [GEO study](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866) and
[primary paper](https://doi.org/10.1016/j.imlet.2018.10.005) concern venom allergy
and immunotherapy. There are 11 exact pre/12-month pairs; exclude the unmatched
12-month array only from that paired question and retain it in the inventory.
The early-treatment group comprises different people; neither it nor the
beekeepers can supply missing visits for the paired participants.

The matrix is author-processed RMA expression with BrainArray Entrez custom CDF
version 20, not RNA-seq counts. All 24 reported blood-count rows belong to the
early-treatment or beekeeper groups; **none belongs to the 22 paired assays**.
A paired whole-blood expression comparison therefore cannot quietly claim cell
composition adjustment. Pairing addresses person-level intercepts but does not
separate treatment from elapsed time, secular change or an unreported
time-aligned processing batch. This is an independent allergy-response endpoint,
not a direct natural-envenomation injury or efficacy estimate.

## 4. N0 decision, attempted falsification and remaining admission

The [search receipt](n0-searches.json) records six executed Europe PMC queries,
complete returned counts for those exact queries, supplementary web searches,
the original studies and a preprint query. The source papers already analyse
these response datasets. The proposed contribution is a transparent biological
unit/design and response-stability benchmark, not a claim to discover the
response mechanism. Bounded zero-hit searches are not evidence that no reuse
exists. No standalone paper is promised; Toxicon: X or Toxins is only a
conditional reproducibility venue after N2. N1 must be refreshed immediately
before execution.

Strongest disconfirming points retained:

- A balanced complete donor-by-cell experiment has the same equal-weight cell
  mean differences with or without donor intercepts. Blocking alone cannot be
  advertised as a new point-estimate discovery. The useful incremental question
  is donor heterogeneity and sensitivity, with appropriately bounded claims.
- Four related or batch-correlated donor contexts can agree for reasons other
  than transportable biology. Leaving one donor out is sensitivity, not
  independent external validation.
- If a real unrecorded batch is identical to condition, the isolated condition
  effect is not identifiable, even though the reduced matrix has full rank.
- A sample name, run accession, gene row or culture well does not independently
  establish a person or animal. Source-specific maps and limits remain attached.

Actual negative checks reject a missing or duplicated donor/cell, detect the
perfectly confounded counterexample and distinguish a negative continuous
normalized value from an invalid negative count. The first audit attempt
incorrectly applied nonnegativity to every table, failed on the NanoString
normalized export, and is retained in [execution attempts](execution-attempts.json).
The repaired run passed without recoding the source or dropping its four
negative normalized values. Independent review subsequently found that a glob
could include an unregistered extra matrix. The final script selects only the
six matrices in the verified 14-object manifest family. A private hardlink copy
with an invented additional matrix sharing the same sample headers produced
an identical receipt, proving the extra file was ignored. The original receipt
is retained; all scientific checks and private design hashes were unchanged.
No inferential model, differential-expression test,
pathway analysis, clinical prediction or source-supplied script was executed.

### Reproduction

Run the self-check, then the source audit with the already received originals
and a **new** private output directory outside the checkout:

```sh
cd research/qualification/venomics-designs-2026-12-11/t06
python qualify_designs.py --self-test
python qualify_designs.py \
  --source-root /path/to/acquisition/t06 \
  --private-output /path/outside/repository/new-design-directory \
  --receipt /path/to/new-aggregate-receipt.json
```

The receipt records source, script, rank-helper and private-design hashes.
It is design qualification, not N1 acceptance or a scientific-result receipt.
