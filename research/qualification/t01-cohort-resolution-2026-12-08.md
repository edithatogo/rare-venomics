# T01 — selected cohort and covariate resolution

8 December 2026. The owner selects the question: **How reproducible are the
magnitude, direction and biological interpretation of disease-associated
methylation effects across independently constituted rare-disease cohorts,
and what determines the limits of their transportability?**

## What was executed

The [aggregate receipt](t01-cohort-resolution-2026-12-08.json) records fresh
HTTP-200 acquisition and exact-pin verification of the two official GEO
metadata sources, Butcher supplementary PDF/workbook and the existing pinned
Brazilian curated metadata. The new [candidate
projector](../../scripts/cohort_source_manifest.py)
reuses both existing molecular source receivers and the bounded standard-library
workbook reader. It creates a private manifest suitable for the next E0/QC
consumer; it does not load IDAT contents, fit disease effects or admit a cohort.

1. Source: GSE97362, GPL13534 HM450

   Received scope: 235 assay records; pinned original S2a and S4

   Exact selected source component: 11 source-defined KMT2D LOF discovery cases
   and their 11 native controls; 11 exact collection-age label joins

   Remaining scientific decision: Raw-assay duplicate review, actual QC and
   post-QC design

2. Source: GSE116300, GPL13534 HM450

   Received scope: 44 assay records; all 29 curated case joins reproduced

   Exact selected source component: Nine explicitly source-pathogenic KMT2D
   cases and nine native controls, excluding six parental controls and other
   unselected cases

   Remaining scientific decision: Raw-assay duplicate review, actual QC and
   post-QC design

3. Source: GSE218186, GPL21145 EPIC v1

   Received scope: Existing 62-assay source receipt only; not rerun in this
   increment

   Exact selected source component: Conditional seven-case/55-control published
   cohort

   Remaining scientific decision: Separate EPIC, source-unit, covariate and QC
   qualification if selected

All 279 HM450 input assays have a disposition: **40 held candidates and 239
not selected for this comparison**. These scoped dispositions do not rewrite
the historical 341-assay inventory or its 257 held/84 scope-excluded counts.
The selected array keys are unique and both IDAT channel references agree.
Array uniqueness does not establish person or specimen independence.

The private manifest separates source label, assay, array key, participant,
specimen and family fields. The latter three remain null when not explicitly
established. It preserves original GEO age, published case collection age and
Brazilian diagnosis age in different fields. Policy v2 records the completed
source-recruitment review and retains the specific raw-assay duplicate/QC,
post-QC design, method and N1 holds. It emits no individual covariate values
in its public receipt. Final replay r4 uses the same verified input bytes;
prior successful attempts remain recorded and their private outputs retained.

The [historical source
run](https://github.com/edithatogo/rare-venomics/actions/runs/45902260842/job/140190611289)
also passed the Brazilian source-receiving step. Thus old text awaiting an
actual 18-assay source replay is historical. Source molecular eligibility and
the selected source-assay bridge are now received; this does not supply
verified biological independence or QC admission.

## Prospective covariate decision

Use **sex and study-specific chip** as the shared candidate primary adjustment
for the two HM450 arms. This changes the candidate primary estimand to a
within-source-cohort case/control blood association conditional on those
covariates. It does not estimate an age-independent causal effect. Freeze the
final model only after actual QC, post-QC rank and the applicable N1 review.
The candidate source manifest therefore has no primary age column.

- For discovery, the explicitly labelled Table S4 blood-collection age is the
  primary-source anchor for the 11 cases. Exact joins reproduce nine numerical
  disagreements with current GEO. Preserve both versions and the unexplained
  change; do not silently overwrite GEO or select values by disease effects.
  The workbook header does not explicitly state the age unit: interpretation
  as years is inferred from study context and is labelled accordingly in both
  private manifest and public receipt. No unqualified collection-age-in-years
  assertion or automatic primary adjustment follows.
- The 11 native-control recorded ages have year units in GEO, but the S6
  header does not verify collection-time semantics. Any discovery
  age-adjusted sensitivity must explicitly state this measurement assumption
  or remain held; distinguish published-case/GEO-control and all-GEO versions.
  This ambiguity need not block the separately specified sex/chip estimand.
- Brazilian curated ages are diagnosis ages, not collection ages. They are
  excluded from methylation age adjustment. No control ages are imputed.
- Retain the existing array-row and row-plus-column sensitivities, full-rank
  and residual-degree-of-freedom requirements. Their substantial pre-QC
  variance inflation is an interpretation limit, not a reason to select a
  convenient significant model.

This is a prospective source-policy decision before inspecting disease
effects. Historical age-adjusted candidate models remain identifiable in Git;
N1 is not frozen by this receipt.

Independent metadata-only rank checks reproduce the shared sex/chip design:

1. Source: GSE97362

   Assays: 22

   Rank / columns: 7 / 7

   Residual df: 15

   Leave-one-assay-out estimable: 22 / 22

   Minimum LOO df: 14

2. Source: GSE116300

   Assays: 18

   Rank / columns: 6 / 6

   Residual df: 12

   Leave-one-assay-out estimable: 18 / 18

   Minimum LOO df: 11

Unused categorical levels were dropped and rebuilt for every subset.
NumPy 2.3.5 on Python 3.12.16, SVD rank tolerance 1e-10; adding the case
column to the nuisance-only design independently checked estimability.
These are pre-QC source-assay design facts, not disease effects or post-QC
admission. Repeat the same factor-level handling after actual sample QC.

## Independence evidence and its limits

The [Butcher Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/)
describe individually recruited discovery cases and age/sex-matched native
controls, with pooled North American control recruitment. The
[Sobreira/Brucato Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/)
describe Brazilian probands and unaffected matched controls from the same
centres. These are affirmative study-constitution facts, stronger than two
different accession numbers. Selected parental controls are excluded.

The source-constitution review is **complete at the level of
source-reported distinct recruitment with no known overlap** for these two
selected HM450 cohorts. The machine-readable assessment cites the original
Methods and exact section locators. The permitted description is a qualified
between-study comparison of independently recruited source cohorts. No
additional private names or genetic unrelatedness certificate is required
for this scope. Genetic relatedness and direct person-level overlap remain
unverified, and raw-assay duplicate review belongs in prospective QC. If
material overlap emerges, restrict affected rows or use a justified
dependence-aware design; different labels or array keys alone do not prove
person-level independence.

The source label is retained as evidence, not manufactured into an observed
participant or specimen identifier. This increment leaves the structural
declarations held for the responsible scientific review; no new independent
participant count is asserted. GSE218186, later classifier publications and
the 2019 ageing reanalysis do not automatically add independent participants.

## Reproduction and receiving boundary

Use the five source URLs and exact identities in the JSON receipt, in an
appropriate source-review working directory:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/cohort_source_manifest.py \
  --discovery-geo data/bronze/GSE97362.soft \
  --discovery-supplement data/bronze/mmc1.pdf \
  --discovery-workbook data/bronze/mmc2.xlsx \
  --replication-geo data/bronze/GSE116300.soft \
  --replication-curated data/bronze/metadata_GSE116300_curated.csv \
  --out data/silver/t01-cohort-source-2026-12-08-r4
```

The output directory must be new and under ignored `data/silver`; private
files use mode 0600 and the directory mode 0700. Existing outputs are never
overwritten. Only the aggregate receipt may be reviewed for public release.
Do not register the private manifest as a public Hub pipeline input.

Actual local validation: five focused synthetic regression tests passed;
Ruff check/format and strict Pyright passed. Tests cover duplicate and
ambiguous assay/label joins, source/IDAT mismatch, diagnosis-versus-collection
age semantics, unsupported/formula cells, source pins, complete dispositions,
private output, immutable input snapshots and non-overwrite. Coverage: 168/169
statements and 57/58
branch outcomes in unit tests; the CLI entrypoint was additionally exercised
by the actual five-source replay. Actual Python and `pdftotext` versions,
timings and code/source/output digests are in the JSON receipt.

The local full strict baseline remains separately blocked by unavailable
pinned Rust/scanner/toolchain components; targeted success is not a full
gate pass. Require exact-current-base hosted native hook, strict/privacy/
dependency/provider checks and independent review before receiving this
candidate. Current-use institutional determination is already received;
this source replay neither requests nor grants another determination.
Production sample QC, accepted assay policy, post-QC design, method/workload
acceptance, final scientific admission and N1 remain outstanding. No E2/E3
execution, raw assay publication or clinical validation follows.
