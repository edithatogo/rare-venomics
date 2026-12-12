# T01 identity and covariate curation — 23 November 2026

## Bounded result

Three fresh official GEO series records reconcile to the retained **341 assay
records**. The GSE116300 design statement now explains the **27 versus 29**
difference at group level: it describes 27 probands and two additional clinic
recruits subsequently dropped as not having Kabuki syndrome. It does not name
the two corresponding assay records. No sample identity, molecular eligibility,
overlap or analysis partition was assigned.

The existing declaration disposition remains **257 held, 84 KMT2D-review-scope
exclusions and zero ready/admitted**. This increment adds a source-specific
covariate availability audit and inheritance evidence for ten previously
established exact paper-to-GEO label joins. It creates no new
donor–specimen–assay links. The [machine
receipt](t01-identity-covariates-2026-11-23.json) contains exact source hashes,
predicates and local derivation identities. The [T01
parent](../../conductor/tracks/t01-sources/plan.md) remains open.

Base: `aa2d24502cd0dffc070a5c9c09651d95c5b516e8`. All row-level source work
remains under ignored `data/bronze/` and `data/silver/`; these two committed
receipts contain aggregates only.

## GSE116300: resolved source explanation, unresolved named bridge

The [official series
text](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300&targ=self&form=text&view=full)
describes 48 study inputs: four synthetic methylation controls, six parental
controls, nine age-matched controls, 27 probands with a Kabuki phenotype and two
additional clinic recruits subsequently excluded as not having Kabuki syndrome.
It also reports randomization across four 12-well chips.

The series accession list exactly matches the 44 retained GEO records: 29
case-labelled assays, nine controls and six case-parent assays. This is an
inventory check. Neither agreement of totals nor the case labels identifies the
two excluded recruits or supplies the paper's `KS` to GEO `PAT` crosswalk. No
additional record was excluded by this review. The [previously
recorded](t01-source-followup-2026-11-23.json) 36 described case/control arrays
and 38 samples used for ancestry QC remain distinct source-reported sets.

The nine controls' reported age matching is useful study provenance, but
individual ages remain absent from the GEO characteristics. Likewise, source
randomization does not establish the rank or independence of a future analysis
design. [Retained sample
source](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300&targ=gsm&form=text&view=brief)

## Covariates tied to the existing review roles

These counts were recomputed from the original SOFT characteristics and the
unchanged local declarations. A `case` role denotes the current review
candidate, not confirmed eligibility. Numeric, left-censored, explicitly missing
and absent age fields remain separate.

1. Series and existing review role: GSE97362 candidate cases

   Assays: 37

   Numeric age: 37

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 0

   Sex supplied: 37

2. Series and existing review role: GSE97362 source controls

   Assays: 125

   Numeric age: 124

   Left-censored age: 0

   Explicit age `NA`: 1

   Age not supplied: 0

   Sex supplied: 125

3. Series and existing review role: GSE97362 scope exclusions

   Assays: 73

   Numeric age: 71

   Left-censored age: 2

   Explicit age `NA`: 0

   Age not supplied: 0

   Sex supplied: 73

4. Series and existing review role: GSE116300 candidate cases

   Assays: 24

   Numeric age: 0

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 24

   Sex supplied: 24

5. Series and existing review role: GSE116300 source controls

   Assays: 9

   Numeric age: 0

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 9

   Sex supplied: 9

6. Series and existing review role: GSE116300 scope exclusions

   Assays: 11

   Numeric age: 0

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 11

   Sex supplied: 11

7. Series and existing review role: GSE218186 candidate cases

   Assays: 7

   Numeric age: 0

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 7

   Sex supplied: 0

8. Series and existing review role: GSE218186 source controls

   Assays: 55

   Numeric age: 0

   Left-censored age: 0

   Explicit age `NA`: 0

   Age not supplied: 55

   Sex supplied: 0

Across the 68 candidates, 37 have numeric age and 61 have recorded sex. Across
the 189 source controls, 124 have numeric age, one has explicit `NA`, 64 have no
age field and 134 have recorded sex. The two left-censored ages belong to the
current scope-excluded source group; they were not converted to exact numbers.
None of the 341 retained GEO characteristic sets supplies an explicit
cell-fraction covariate. This last finding concerns those metadata fields, not
the existence of clinical measurements elsewhere.
[GSE97362](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362&targ=gsm&form=text&view=brief),
[GSE116300](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300&targ=gsm&form=text&view=brief),
[GSE218186](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186&targ=gsm&form=text&view=brief)

The native GSE97362 KMT2D discovery comparison has numeric age and recorded sex
for all 11 source cases and 11 source controls. This identifies a usable source
of declared covariates when that comparison is eventually specified; it does not
qualify its molecular subset, identities, batch design or independent subjects.
No covariate was imputed or inferred from methylation.

## Existing exact joins: additional inheritance provenance

All ten sample labels in the original paper's Table 2 uniquely match the
complete GEO description field in the KMT2D sequence-variant group. The
predicate flattens XML inline text and collapses whitespace; it performs no
number extraction, fuzzy matching or label translation. Those joins were already
established in the [prior curation](t01-cohort-curation-2026-11-23.md). This
increment attaches the table's source-reported inheritance: **two de novo and
eight inherited**. The local join sidecar is hashed in the machine receipt; no
study pseudonyms or variants are reproduced here. [Original article and Table
2](https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/)

Inheritance does not identify a parent or establish biological independence. The
paper describes these ten as the uncertain-variant group; its
methylation-signature classifications remain separate from independent molecular
eligibility. All ten declarations stay held.

The same article identifies three sources for controls, with further information
in supplementary Table S6. These origins have not been assigned to individual
assays. Its cohort-level ancestry statements and separate cell-type robustness
assessment also do not supply per-assay ancestry or cell-fraction vectors.
Original supplementary variant, phenotype and control-provenance tables remain
relevant unresolved inputs. [Original article
XML](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=5420353)

## Provenance, access and executed checks

The new plain-text series responses were retrieved on 23 November 2026 UTC:

1. Series: GSE97362

   Bytes: 10,344

   SHA-256: `5159bb5379cca45f702d49dcf65b2d1eeba94bc72936df3c28ed0b3bbce3e342`

2. Series: GSE116300

   Bytes: 5,094

   SHA-256: `d452f5c96e400ee27759307b593901675ab13d2919f02fbd12eccdfbf91fb5d5`

3. Series: GSE218186

   Bytes: 4,955

   SHA-256: `7be3fdb9903d099eaab10d84ed4585c7ed65c528af47d3533099acfd349248d3`

Their retained paths are
`data/silver/qc-semantics-curation-20261123/<accession>.series.soft`. The
existing sample SOFT files and complete Butcher article XML were checked against
their prior hashes before parsing. The series/sample/catalogue accession sets
agree exactly for all three series. The declaration and existing contract-report
hashes also remain unchanged.

The actual aggregation command was:

```sh
python data/silver/qc-semantics-curation-20261123/curate.py
```

It completed with Python **3.12.14**, exit **0**. Two initial diagnostic-script
assumptions were corrected to the existing report schema and the explicitly
selected three-series catalogue scope; their failed outcomes are retained
locally. No source discrepancy was waived. The command did not run the
sample-contract CLI again or perform a scientific analysis. Combined strict
verification and the actual commit hook are recorded by the integration owner
separately.

Public lookup of the publisher article encountered a non-retryable
identity-provider redirect, and the GEO HTML viewer returned a browser
challenge. The documented GEO text endpoints independently returned `geo/text`
responses without credentials or challenge handling. No original supplement was
obtained, and no new supplement download was attempted. The [six earlier failed
retrievals](t01-source-followup-2026-11-23.json), including their access
boundaries and original hashes, are preserved; the previously blocked endpoints
were not retried.

## Next curation boundary

The highest-value remaining input is an explicit original sample/variant bridge
identifying the GSE116300 paper records and the two excluded clinic recruits.
Original case-variant and control-provenance tables for GSE97362 and GSE218186
remain necessary for the affected claims. An array key, equal count, source
inheritance label or methylation-derived classification cannot replace these
links.

Use the recorded covariate availability when selecting the eventual comparison
and its requirements. Keep native controls explicit, declare handling of
missing/censored covariates, and verify identities, independence and the
selected technical QC before admission. Source curation and independent
technical implementation can continue in parallel; this receipt does not close
T01 or authorize disease inference.

## 25 November — primary-study recruitment and reuse reconciliation

This is a bounded study-level source review, not a new participant-linkage
receipt. No array outcomes were opened, no identifiers inferred, no new sample
joins or declarations changed. Previously retained source manifests and exact
joins remain authoritative.

1. Series / primary source: GSE97362 — [Butcher
   2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/)

   Study-level evidence: Native KMT2D discovery 11 molecularly confirmed
   loss-of-function cases and 11 matching controls; retain native comparator
   rather than unrelated GEO controls.

   Admission limitation: Prior 11/11 case and control source joins, complete
   numeric age and reported sex and pre-QC design are accepted as metadata
   evidence. Age units, individual control recruitment site,
   participant/specimen and material familial dependence remain unresolved.

2. Series / primary source: GSE116300 — [Sobreira
   2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/),
   [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)

   Study-level evidence: Patient-sample methods describe 27 Brazilian probands
   and nine unaffected controls matched for age, sex and ethnicity from the same
   centers, with peripheral-blood DNA. Published supervised comparison uses nine
   KMT2D cases and nine controls.

   Admission limitation: 44 deposited arrays (29 patient-labelled, nine
   control-labelled, six parent-labelled) are not 44 independent people; KS/PAT
   labels, two excluded clinic recruits and the precise nine-case molecular
   subset have no verified bridge. Do not match labels by number or infer case
   status from methylation.

3. Series / primary source: GSE218186 — [Hildonen
   2023](https://onlinelibrary.wiley.com/doi/10.1111/cge.14304),
   [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186)

   Study-level evidence: IC1 seven P/LP KMT2D cases and 55 healthy controls; PC
   19 cases and 57 controls from GSE97362 used in prior classifier training.
   Published signature and cross-study normalization are prior art, not new
   independent training observations.

   Admission limitation: IC2 is not presumed part of public IC1. Exact
   case/assay molecular assignments, participant/specimen independence and
   control overlap remain unresolved; deposited IC1 age/sex are absent, so
   chip-adjusted replication has a different covariate contract.

4. Series / primary source: [Niceta
   2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11220151/)

   Study-level evidence: External RH group includes seven previously
   characterized molecularly confirmed cases, one VUS and 55 healthy controls;
   the previous-characterization reference 34 [explicitly resolves to
   Hildonen](https://www.nature.com/articles/s41431-024-01597-9).

   Admission limitation: Case reuse is explicit at publication level; actual
   assay membership and control reuse are unresolved. Do not count a new
   independent seven-case replication cohort. Raw data are available on request;
   no request or transfer made.

The [living study–dataset ledger](../literature/README.md) now contains these
original-series and explicit public-training edges. The Niceta relationship
remains separately unresolved at exact-assay level, rather than being promoted
to an unverified GEO accession edge. Recruitment in distinct countries/centers
lowers one potential overlap concern but cannot establish individual
independence.

Retrieval boundary: read the accessible primary article and GEO metadata pages;
direct original-document retrieval via PMC object storage / PubMed full-text
connector was unavailable in this review. No new original supplement bytes or
digest were obtained, and earlier failed retrievals are retained. The evidence
supports native same-study controls, not a new sample crosswalk. Preserve 257
held / 84 review-scope exclusions / zero admitted, including 22 held for the
priority native 11+11 comparison.

**Disposition:** first seek an explicit source label bridge and resolve material
duplicate/family/control overlap and covariate semantics using existing public
study materials; accept source-reported biological units only at their
documented scope. Do not require private identifiers, invent family blocks or
assert unrelatedness where unreported. Record any defensible restricted or
sensitivity estimand before freeze; without adequate evidence, hold the affected
comparison. Do not pool controls across sources or count repeated published
cases twice. Cohort QC, design recheck after QC, institutional determination,
observed device and final N1 remain separate.

## 27 November — recovered published metadata bridge and position-design sensitivity

Executed 27 November Australia/Brisbane (26 November UTC) against Rare-Venomics
main `b178fc753d5ff1f662662ba6541ff88fad88d2a7`. [Martin-Herranz et al. 2019,
PMID 31409373](https://pmc.ncbi.nlm.nih.gov/articles/PMC6693144/), DOI
10.1186/s13059-019-1753-9, explicitly used GSE116300 and GSE97362. Their
[companion repository](https://github.com/demh/epigenetic_ageing_clock) retains
GEO metadata, source supplements and curated molecular records. Pin commit
`6fd592a4672a0281818a2a4c45ddf239b892097d`, tree
`335453ff9086e865fde43b44ae729e197b440b8b`. The paper included some
methylation-predicted VUS; these are not molecular eligibility evidence. This is
historical metadata evidence, not an independent cohort. No methylation matrices
or derived disease effects were intentionally retrieved for this reconciliation;
no source-level rows, ages, variants or pseudonym crosswalks are republished.

1. Retrieved object at pinned companion commit: [GSE116300 GEO
   metadata](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE116300/metadata_GSE116300.tsv)

   Git blob: `fe9791fc96dd1991037c6cd93f8117502bd28c9a`

   Actual scope: 44 rows

2. Retrieved object at pinned companion commit: [GSE116300 curated
   cases](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE116300/metadata_GSE116300_curated.csv)

   Git blob: `c696ef1982eb70591e451832eeee4aa3518e0897`

   Actual scope: 29 rows

3. Retrieved object at pinned companion commit: [Retained Sobreira supplement
   1](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE116300/41431_2017_23_MOESM1_ESM.xlsx)

   Git blob: `1c43a8940b7b1f793732ad5d5393e5b678a3e0cf`

   Actual scope: Actual 18,650 bytes; all 12 ZIP-entry lengths and CRC-32
   checked; one worksheet

4. Retrieved object at pinned companion commit: [GSE97362 GEO
   metadata](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE97362/metadata_GSE97362.tsv)

   Git blob: `3fd3b93c4fc4b3a7fe8663b9a985ca908c7fbe91`

   Actual scope: 235 rows

5. Retrieved object at pinned companion commit: [GSE97362 curated KMT2D
   metadata](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE97362/KMT2D_info_final.tsv)

   Git blob: `6db9c352341b381c8d325157b5fc5732766586f1`

   Actual scope: 38 rows; no discovery expansion

6. Retrieved object at pinned companion commit: [Companion
   preparation](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/build_cases_final.R)

   Git blob: `0df26ba1f526e86a31de36944e5e3b95dbcbf882`

   Actual scope: Lines 61–80 parse GEO age into Age_years; 117–121 read curated
   Brazilian ages

Actual in-memory parsing and exact accession-set joins. The connector supplied
the workbook copy as base64; decoded it, verified each entry's CRC/length, read
needed worksheet cells and independently compared primary [Sobreira Table
1](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/) molecular descriptions.
Matching uses unique protein change (one-letter to three-letter amino-acid
notation and Ter to asterisk) or exact splice change, not PAT/KS numeric
similarity. No new repo parser or dependency. The historical workbook copy has
not been independently matched to publisher bytes. Direct GEO brief-SOFT, PMC
object manifest and pinned raw-file retrieval were inaccessible/cache miss;
direct network failed DNS. Do not equate ZIP integrity with verified publisher
origin. Preserve earlier failed retrievals.

### Source and age disposition

- Committed catalogue blob `18e4085d649a8f72e31dafa6d925d07fe3de6ddb` has 2,532
  memberships. Historical GEO accession sets match all 44 GSE116300 and 235
  GSE97362 catalogue accessions exactly, no missing/extra; not a fieldwise fresh
  GEO replay.
- All 29 Brazilian curated cases join by unique GEO accession to retained GEO,
  with 29/29 normalized sample-label, chip, position and sex concordance. GEO
  explicitly labels nine KMT2D pathogenic cases; these same nine have curated
  Pathogenic YES. The nine distinct variant descriptions map uniquely to primary
  Table 1 (five frameshift, three nonsense, one splice change). This is a strong
  secondary-source molecular bridge, not a new ACMG adjudication or assumption
  of independence. Preserve the other 20 case labels; the two dropped clinic
  recruits remain individually unresolved.
- 27/29 curated case ages present, including nine of nine selected cases; no
  native-control ages. Workbook column headings identify 28 patient columns and
  its sole age field as **Age at diagnosis**. Do not force the 28 columns into
  the 27-proband publication count. Compare the nine molecularly concordant
  study labels to workbook columns: nine of nine matched, nine of nine reported
  sex and nine of nine parseable diagnosis ages agree after years/months
  conversion within 0.0051 years (maximum absolute rounding discrepancy
  0.0033333333333331883 years). The curated Age_years field is
  diagnosis-age-derived for those nine, not a verified sampling age. Do not use
  it as sampling-age adjustment or impute native controls. Retain the proposed
  sex/chip replication estimand.
- GSE97362's historical GEO metadata explicitly labels all 235 age fields "age
  (years)", including 22 selected native discovery assay records, all numeric.
  This strengthens the source-unit evidence, not a new verification of
  contemporary numeric values or sampling-time semantics. Reconcile current
  source in the approved replay. No new participant, specimen or family joins.
- Martin-Herranz explicitly reused both series; no new independent sample is
  implied. Prior age-effect results were not used for eligibility.

### Actual metadata-only position preflight

The original [Sobreira paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/)
reports array-row imbalance. Constructed case indicator, nuisance covariates and
categorical chip/row/column designs from retained GEO. Partial-pivot elimination
at 1e-10 and independently twice-reorthogonalized Gram-Schmidt checked
rank/estimability; reciprocal residual sum of squares of case after projection
off nuisance gives case variance factor. SE multipliers assume unchanged
residual variance and are design-only, not measured disease effect or power. No
disease outcomes analyzed.

1. Series: GSE97362 11+11

   Design: case, age, sex, chip

   Rank/columns: 8/8

   Residual df: 14

   Variance factor: 0.4022553381

   Relative SE: 1

   LOO estimable: 22/22

2. Series: GSE97362

   Design: + row

   Rank/columns: 13/13

   Residual df: 9

   Variance factor: 1.1597263524

   Relative SE: 1.697958

   LOO estimable: 22/22

3. Series: GSE97362

   Design: + row and column

   Rank/columns: 14/14

   Residual df: 8

   Variance factor: 1.1823988491

   Relative SE: 1.714475

   LOO estimable: 22/22

4. Series: GSE116300 9+9

   Design: case, sex, chip

   Rank/columns: 6/6

   Residual df: 12

   Variance factor: 0.2292682927

   Relative SE: 1

   LOO estimable: 18/18

5. Series: GSE116300

   Design: + row

   Rank/columns: 11/11

   Residual df: 7

   Variance factor: 2.0000000000

   Relative SE: 2.953541

   LOO estimable: 17/18

6. Series: GSE116300

   Design: + row and column

   Rank/columns: 12/12

   Residual df: 6

   Variance factor: 3.7165605096

   Relative SE: 4.026230

   LOO estimable: 17/18

Brazilian 9+9: one of six rows and one of two columns have both arms; row/column
LOO has minimum residual df 5 and maximum estimable variance factor
6.1285714286. One deletion loses case estimability. Discovery has four shared
rows and two shared columns; row/column LOO remains estimable for all 22,
minimum df 7. The historical discovery primary variance factor 0.4022553381
differs from the received 2026 source replay 0.3915115395397416. Preserve both
actual-source receipts; reconcile current age/sex coding, array joins and other
possible source differences without assuming the cause.

**Prospective handoff:** retain 11+11 discovery and 9+9 Brazilian replication
candidate; require post-QC row and row-plus-column sensitivity where full rank,
case estimability and at least five residual df permit. If the sensitivity is
nonestimable or cannot sustain robust interpretation, restrict the claim or hold
independent replication, not select a significant model. No changes to actual
declarations; 257 held / 84 scope-excluded / zero admitted, selected discovery
22 held. Material independence, individual control origins, source-version
replay, applicable institutional determination, approved environment/observed
official device, actual cohort QC and final N1 remain necessary. Current device
check returned no connected Desktop Commander target. No HREC submission or
decision, human cohort outcome processing, HF upload or third-party contact.
T01/N1 plan files are owned by concurrent PR #43; send these exact prospective
requirements via issue #15 for noncompeting receiving. Do not alter V01 #42 or
shared dependency graph.

### 27 November — executable candidate receiver (pending hosted source replay)

Correction to the discovery age-unit status: the accepted original-source
workflow in PR #16 already explicitly required the official GEO `age (years)`
field on every selected discovery record. Its S6 control workbook has no
independently stated age unit. The historical 235-record companion snapshot
corroborates the GEO field rather than supplying the first evidence for years.
Sampling-time semantics, current-versus-historical design variance factor, and
independence remain separate questions.

Extend the existing molecular-source workflow, not the data platform:
`scripts/replication_source_replay.py` uses the previously pinned official
GSE116300 source SHA-256 and exact companion curated CSV Git blob. The receiver
checks all 44 assay records and 29 unique case joins, exact normalized label,
chip, position, sex and source gene/classification concordance, nine
source-pathogenic KMT2D cases, nine native controls and finite nonnegative
diagnosis ages. It does not infer sampling age, participant/specimen or
independent status, nor import outcome-based VUS classifications. Only an
ignored/temporary local manifest and molecular-decision ledger contain selected
source rows. Emit aggregate counts and digests only; no public row-level output
or artifacts. Reuse the existing sample-contract CLI and require the expected 18
held / zero ready / zero admitted (exit 2) in the actual source run. The
candidate preserves all historical inventory declarations, source rights,
institution/device and scientific holds. No new dependencies or clinical arrays.

Actual local red/green regression on isolated code: first test run failed before
the module existed; eight subsequent fictional-source tests passed, including
full branch coverage in the new receiver (86 statements, 40 branch
opportunities; no missing lines/branches). Strict full-worktree and pinned
current-source hosted checks remain required. Fresh official source retrieval in
the local container failed DNS; the prior hash is not a new transfer receipt. Do
not claim actual 18-assay validation until the hosted source replay runs and
reports it. Prior exact PR #44 documentation-only [strict run
45898168062](https://github.com/edithatogo/rare-venomics/actions/runs/45898168062)
passed all four checks and actual installed hook: artifact 15154862776, SHA-256
613eba9b83b1da1811a101b78a9824cec151329609918a4e89cfb7d4709626c3, ZIP CRC clean,
base b178fc753d5ff1f662662ba6541ff88fad88d2a7, tested candidate
e47c18a596174e2dab114336b1ee57d2eac397f5, tree
5b57655d77a853d349129b3a36d2f4966cb11016, replay commit
7be79be994fe9c36a49d13fb0fb2c8cb34c4785d. Require fresh exact-base strict/hook,
source, privacy, dependency, Codecov and review after the code increment. T01/N1
plan ownership remains with #43, V01 #42 unaffected.

## 29 November — discovery age snapshot reconciliation

The historical/current discovery design variance discrepancy is now resolved
numerically. The pinned historical companion metadata and current official GEO
source contain different ages for nine selected cases. Exact assay joins and an
age-only substitution reproduce both recorded designs. The reason for these
source differences remains unknown. The primary-source follow-up below
establishes a blood-collection-age field for the discovery cases, but neither
source snapshot fully matches its values.

This is a bounded T01 source-metadata and pre-QC design review under the
existing [source-access rules](../source-access-ethics.md), for the selected
GSE97362 11+11 discovery comparison. All calculations used source metadata; only
the designated case/control metadata cells were read from the original workbook.
No methylation values entered the calculations. The historical 27 November
source and design receipts above remain unchanged.

### Actual source identities and field comparison

1. Input received on 29 November 2026: [Historical GSE97362
   metadata](https://github.com/demh/epigenetic_ageing_clock/blob/6fd592a4672a0281818a2a4c45ddf239b892097d/paper/syndromes_screen/metadata_files/GSE97362/metadata_GSE97362.tsv),
   companion revision `6fd592a4672a0281818a2a4c45ddf239b892097d`

   Bytes: 387416

   Exact identity: Git blob `3fd3b93c4fc4b3a7fe8663b9a985ca908c7fbe91`; SHA-256
   `d03d8a167fd4915b8b61afc67a961deac162de8355e51503f999462f777064bc`

2. Input received on 29 November 2026: [Official GSE97362 brief
   SOFT](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362&targ=gsm&form=text&view=brief)

   Bytes: 622682

   Exact identity: SHA-256
   `820228d67ecf030e9f6c5caef5ca0d7451c960c45eb8b770be5d7e68e12458cf`

The fresh official bytes match the accepted source replay, including [PR #52
source job
141267783482](https://github.com/edithatogo/rare-venomics/actions/runs/46237863324/job/141267783482).
The companion snapshot is a historical secondary source; exact Git-object
identity does not make it the current official record.

All 235 assay accessions agree between sources. The exact selected discovery
accession sets also agree: 11 cases and 11 native controls. Matching by assay
accession, with both IDAT-channel references required to agree on each technical
key, gave:

| Field | Differences among 22 selected assays |
| --- | ---: |
| Case/control role | 0 |
| Numeric age from the source `age (years)` field | 9 |
| Sex | 0 |
| Chip identifier | 0 |
| Array position | 0 |

All nine age differences are among cases; none is among controls. Replacing only
the historical age values with current-source values produces a design matrix
exactly equal to the current-source matrix. This resolves the numerical
discrepancy without attributing it to a coding error or assuming why the age
fields differ.

### Reproduced design quantities

The primary design uses an intercept, case indicator, centred source age, female
indicator and categorical chip. Both snapshots give rank 8/8 and 14 residual
degrees of freedom. The inverse of the normal matrix and independent residual
projection of case status off nuisance columns give:

1. Source snapshot: Historical

   Case variance factor, inverse: 0.4022553381291675

   Case variance factor, residual projection: 0.4022553381291673

2. Source snapshot: Current official GEO

   Case variance factor, inverse: 0.3915115395397416

   Case variance factor, residual projection: 0.39151153953974155

Both original receipts therefore reproduce from their own source inputs. The
affected discovery position sensitivities were also replayed:

1. Design: Primary

   Historical variance factor: 0.402255338129

   Current variance factor: 0.391511539540

   Current relative SE: 1.000000

   Rank/columns: 8/8

   Residual df: 14

   Current LOO estimable: 22/22

2. Design: Primary + categorical row

   Historical variance factor: 1.159726352392

   Current variance factor: 1.089515830162

   Current relative SE: 1.668186

   Rank/columns: 13/13

   Residual df: 9

   Current LOO estimable: 22/22

3. Design: Primary + categorical row and column

   Historical variance factor: 1.182398849068

   Current variance factor: 1.119292623927

   Current relative SE: 1.690828

   Rank/columns: 14/14

   Residual df: 8

   Current LOO estimable: 22/22

Relative SE is the square root of the variance-factor ratio to the same
snapshot's primary design, assuming unchanged residual variance. These are
metadata-only design quantities, not measured standard errors, disease effects
or power. Minimum current leave-one-assay-out residual df is respectively 13, 8
and 7. Historical position factors also reproduce the preserved 27 November
receipt. Brazilian source/design results are unchanged by this discovery-only
review.

### Execution, aggregate output and remaining limits

Executed source hash/Git-blob checks, unique accession joins, selected-field
comparison, rank/estimability checks, the two numerical calculations, age-only
substitution and the existing position-sensitivity definitions using Python
3.12.14 and NumPy 2.3.5. A separate receiving replay produced identical bytes
for the original numerical aggregate. The temporary analysis helper adds no
repository runtime, workflow or dependency.

The [public aggregate receipt](t01-discovery-age-reconciliation-2026-11-29.json)
is 5996 bytes, SHA-256
`2a08f9db3da8143433469a77ee9b356739c5c8e1f06ffd3038c7de44076da00c`. It contains
input URLs/identities, counts and design results, with no individual assay
labels, age values or covariate rows. The complete local aggregate was
independently replayed at SHA-256
`7af4522f6a12998ba0578af87ad268e5a6a4fedc5a8f54bfc59f3612d68e9bcd`; the public
projection omits only age-change direction counts and the maximum absolute age
difference, which are unnecessary to establish the attribution. The public
receipt also adds the bounded primary age-field review below.

Use the named current official snapshot to reproduce the current-source metadata
design, while retaining the historical calculations with their historical
source. Selecting ages for scientific adjustment remains held pending the field
binding below. Source age units are explicit. The primary follow-up below
establishes a published blood-collection-age field for the discovery cases,
while its discordance with both source snapshots and the generic control-age
header leave the sampling-age interpretation incomplete. Reconcile the
field/value binding and required control timing before freezing an age-adjusted
scientific estimand.

No declarations or admission decisions changed: discovery 22 held, Brazilian
replication 18 held, global 257 held / 84 scope-excluded / zero admitted.
Material participant/specimen/family and control-origin uncertainty, scientific
cohort QC and post-QC estimability, the applicable institutional determination,
actual official-device evidence and N1 freeze remain separate open gates. No
disease inference, patient-level data release or E2/E3 acceptance follows.

### Primary age-field follow-up — 29 November

The original [Butcher 2017 Document
S2](https://pmc-oa-opendata.s3.amazonaws.com/PMC5420353.1/mmc2.xlsx), declared
by the [official PMC version-1
manifest](https://pmc-oa-opendata.s3.amazonaws.com/PMC5420353.1/PMC5420353.1.json),
was received as 153288 bytes, SHA-256
`cf50f0b1c733aeed612dfc5756bdf6e2d712ebcb5cf4635746ddd398180204a1`. Worksheet
`TS4.KMT2Dphenotype`, Table S4 part (a), explicitly describes the discovery
KMT2D loss-of-function cohort used to derive the DNAm signature (heading A3).
The age header C4 is **“Age at Blood Collection”**. All 11 unique source labels
in A5:A15 join exactly, after whitespace normalization, to both the current GEO
`Sample_description` and historical `description` fields. No numeric-label
inference or private identity link was used.

The published age numbers match **2/11 current official GEO values and 10/11
historical companion values**. This establishes the published case field's
temporal meaning and exact source-label bridge, while neither source snapshot
fully agrees numerically. No rounding policy, correction rationale or
alternative age definition was verified; no values were replaced. The control
worksheet `TS6.Controls`, Table S6, labels C3 only **“Age”**, leaving control
timing unverified.

The historical companion's 22 selected assay records declare a last update of 4
May 2017; the 22 current official sample records and [official series
SOFT](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362&targ=self&form=text&view=full)
declare 22 October 2020. The series SOFT is 10344 bytes, SHA-256
`5159bb5379cca45f702d49dcf65b2d1eeba94bc72936df3c28ed0b3bbce3e342`. These update
dates do not explain which fields changed or why. The bounded review of the
primary article's cohort methods, Documents S1/S2 and the GEO records found no
explicit change rationale.

The earlier numerical attribution remains unchanged. The remaining temporal hold
is now specific: reconcile the current/historical case values with the
explicitly labelled primary blood-collection-age field, and establish control
timing. Source date/value agreement alone does not resolve this binding; no
automatic age substitution, declaration change or scientific acceptance follows.
