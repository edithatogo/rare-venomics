# T02 — QC and source-admission handoff (pre-N1)

5 December 2026; prospective decision, no individual-level inputs or
disease outcomes inspected. Retain the [same-platform-first
decision](t02-replication-route-2026-12-05.md)
and [unfrozen N1](../../conductor/tracks/t07-backend-qualification/n1.md).

## Independent technical QC receiving

PR [#102](https://github.com/edithatogo/rare-venomics/pull/102) merged
`f275332226d85166a696ba4b3316353183d5f45a` with exact tested tree
`5f96ecb0a77b6a92ee9156611fb775ae8332ceac`.
Current-base workload artifact 15925187582, 703 bytes, SHA-256
`d910329068aa0248cc1f0aa211985a2b220deae9c8cbea40de46eed9d7c505da`,
independently checked ZIP CRC and one receipt member. Native file
pins and six counts reproduced: 486427 manifest, 408966 fixed eligible,
366308 legacy, 366397 corrected valid, 89 gained, zero lost; 1.894 s,
149778432-byte peak process RSS on Python 3.15.2. Strict artifact
15925681430, 260514 bytes, SHA-256
`239456f0ce95c4a3b1121f2dca6b2041f4f69a9966f3598f7019348471f1f730`,
52 unique CRC-valid members; actual native hook on base 87fcc36,
candidate 7c67879, exact receiving tree, 34/34 strict, 186 harness
tests, 44/44 patch lines. The six reviewed paths were byte-identical
after #101 base refresh; all required gates passed. Receiving-main
verification remains separate. The fixed 95% candidate still fails.
No raw-cohort QC admission.

## Prospective QC decision

[Zhou et al. 2018](https://doi.org/10.1093/nar/gky691) and the
[SeSAMe supplemental
vignette](https://zhou-lab.github.io/sesame-docs/v1.14/supplemental.html)
support separate static masks and observation-specific out-of-band
detection, with documented pOOBAH default 0.05.
[Maksimovic et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC4916993/)
separate sample quality/control assessment from probe filtering
using minfi's different negative-control estimator.
[Improved filtering by detection
p-values](https://pmc.ncbi.nlm.nih.gov/articles/PMC6346546/)
emphasises estimator and cutoff. A recent [EPIC MVP
preprint](https://doi.org/10.64898/2026.04.22.26351491)
reports 96% pOOBAH call rate and a separate probe rule; this is
not peer-reviewed evidence for the exact HM450 paediatric combined
usable-M threshold. [Sobreira et al.](https://doi.org/10.1038/s41431-017-0023-0)
used minfi detection, not pOOBAH. Do not transfer thresholds across
different estimators, denominators, tissues and platforms.

1. Level: File/assay identity

   Proposed rule and limit: Exact source/hash, paired-channel identity,
   supported canonical controls, unambiguous unit; hold required
   missing/inconsistent evidence.

2. Level: Static reference

   Proposed rule and limit: Keep qualified native autosomal recommended-mask
   denominator; disposition duplicate anchors separately for regions. No
   post-failure denominator shrinkage.

3. Level: Measurement

   Proposed rule and limit: Min beads 3, finite in-range pOOBAH <=0.05, valid
   processing masks and finite interior beta for M; no clipping, imputation or
   conversion of NA to zero. Technical rule, not clinical validation.

4. Level: Sample review

   Proposed rule and limit: Report separate detection-only failure and missing-p
   fractions, bead/address, processing mask, endpoints/nonfinite, composite
   usable fraction, intensity/channel/dye/GCT and canonical controls. Preserve
   marginal and exclusive counts, pre-outcome adjudication.

5. Level: Sample policy

   Proposed rule and limit: Preserve proposed >=95% combined eligible usable-M
   threshold and historical rejection (89.59%). It is NOT the detection-only
   call rate. Independent assay/control limits and prospective adjudication
   still needed; no retrospective relaxation.

6. Level: Primary features

   Proposed rule and limit: Complete finite eligible M across retained samples
   per study/contrast; complete native moderation and BH family.

7. Level: Sensitivity

   Proposed rule and limit: >=80% valid observations in each arm, full rank,
   estimable case and >=5 residual df; independent declared family, no
   imputation or rescue of selected p-values.

Do not freeze the proposed sample rule until independently supported
assay-specific acceptance and control ranges are established. If
a different method or threshold is justified before outcomes,
record a new prospective version and qualification. The full-size
synthetic exchange is only a technical test of the existing candidate
feature-family rules. The QC receiver does not perform raw preprocessing
or determine every native rejection cause.

## Molecular eligibility and independence

Use the existing [molecular decision](t01-molecular-decision.md),
[identity/covariate receipt](t01-identity-covariates-2026-11-23.md),
and [age replay](t01-discovery-age-reconciliation-2026-11-29.json).
The public [GSE116300
series](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)
and original article describe phenotype-led recruitment across
multiple causal genes, technical standards and parental/age-matched
controls. A phenotype label, truncating string alone or methylation
signature is not independent P/LP evidence. Use source-established
molecular classification and exact source-assay binding; no new
variant reclassification.

1. Candidate role: GSE97362 proposed discovery 11+11

   Supported evidence: 11 source KMT2D LOF label joins; 22 assay keys and two
   source design replays

   Outstanding gate: Participant/specimen/family units, native controls,
   collection age, QC and post-QC rank

2. Candidate role: GSE116300 proposed replication 9+9

   Supported evidence: Same-centre controls, nine molecular descriptions; 18
   held

   Outstanding gate: Exact eligible case-to-assay mapping; own unrelated native
   controls, exclusion of parental/technical and unsupported diagnoses;
   cross-study participant/control/family independence

3. Candidate role: GSE218186 conditional

   Supported evidence: EPIC v1 role; reported seven-case publication reuse

   Outstanding gate: Separate exact unit/overlap evidence, native controls and
   EPIC method/mask qualification

Table S4's case age is explicitly blood-collection age; prior
11 exact joins match 2/11 current and 10/11 historical values.
Neither fully reconciles numeric ages; control age timing remains
unverified. Brazilian diagnosis age is not collection age. Do
not select convenient covariates, infer unrelatedness from distinct
countries/accessions, identify people or use outcome-derived labels.
Only authorised source-documented linkage can resolve material
dependence; if unavailable, hold or prospectively qualify a suitable
dependent design, not independent E3. Existing 257 held/84 excluded/
zero admitted, selected 22 discovery and 18 replication held unchanged.

## Institutional and N1 gates

The existing [written determination
packet](../source-access-ethics.md#25-november--p1-written-determination-packet-draft-not-submitted)
remains draft. Authorised investigator must establish responsible
institution/personnel, applicable written ethics/review/waiver,
approved secure processing/storage, paediatric rare-disease disclosure
safeguards, retention and permitted outputs. Record actual authority,
reference, date and conditions. No submission, communication or
institutional determination made here. Public deposition alone does
not establish exemption; no restricted human inputs on public
hosted runners. Free hosted applies to eligible synthetic/reference
work; scientific processing requires approved environment.

N1 remains NOT FROZEN. Receive the actual versioned source/admission
ledger and independence, accepted prospective sample/probe QC,
post-QC design, exact selected backend and workload receipts,
institutional determination, updated analysis-specific novelty/journal
review and prospective discovery/replication, feature/region/pathway,
null/sensitivity and multiplicity choices. No outcome-derived tuning
or inspecting held-out effects. This targeted evidence check is not
a final systematic novelty search. E2/E3 remain planned; without
independent eligible E3 retain a bounded benchmark or hold that
claim rather than report independent replication.

## 5 December — measured QC decomposition and remaining decisions

Using only the already qualified unrelated technical artifact 15303996739,
independently rechecked its exact SHA-256, all 88 unique ZIP members/CRCs,
and directly streamed the 486427-row corrected export against the fixed
408966-ID denominator. All IDs were unique and the eligible inventory
was complete. The result reproduced all earlier counts without accessing
a cohort or re-estimating preprocessing. Exact counts:

| Diagnostic at fixed denominator 408966 | Count | Percent |
| --- | ---: | ---: |
| Finite detection p <=0.05 | 366645 | 89.6517 |
| Detection p >0.05 | 42321 | 10.3483 |
| Missing detection p | 0 | 0 |
| Processing mask true | 42569 | 10.4089 |
| Mask true despite detection pass | 248 | 0.0606 |
| Valid finite interior M | 366397 | 89.5911 |

The accepted native exclusive reasons are 292 bead/missing address
and 42277 subsequent detection failures; no further exclusive mask,
missing/nonfinite or endpoint reason. All 42321 detection failures
are masked, and 44 overlap the bead/address reason. 42277/42569
(99.3141%) of rejected probes are assigned the exclusive detection
reason. A 95% valid rule on this fixed denominator requires at least
388518 measurements; shortfall 22121. Distinguish the 89.6517%
detection-only call fraction from the 89.5911% combined fraction.
Separating the two does not make the failing fixture pass. These
are diagnostics on an existing technical artifact, not an independent
population reference or threshold calibration.

**Prospective policy decision:** keep the measurement-level rules and
primary/sensitivity feature families in the existing draft, maintain
the original sample-threshold rejection and scientific hold. Do not
substitute a 90% or other cutoff because of this fixture. The next
sample-policy qualification requires a justified assay-specific
acceptance rule for detection call rate, native control/intensity/
channel/dye/GCT, independently eligible technical reference
material and documented pre-outcome adjudication; report combined
usable-M coverage separately. If there is not sufficient
independent reference evidence, record the uncertainty and ask the
responsible investigator/method reviewer to select a prospective
research criterion with a defensible rationale or hold processing.
A new criterion would be a dated, prospectively requalified
protocol, not retrospective validation of this one fixture. Native
QC summary fields are diagnostics; they are not clinical reference
ranges. No silent missingness imputation or denominator change.
Actual threshold/control range acceptance remains unresolved.

### Source disposition and novelty refresh

Rechecked the original [Sobreira patient-sample and array
methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/):
same-centre age/sex/ethnicity matched controls, original IRB/consent,
four synthetic standards and a separate 27/9 array comparison.
These are group-level evidence, not permission for every proposed
secondary use or individual cross-study independence. Preserve the
existing nine-case molecular description/secondary-source bridge;
source-supported exact classification and study-unit evidence still
needed. No new subject rows, ages, variants or personal linkage
retrieved. The primary case blood-collection-age field is a better
semantic anchor than a generic diagnosis-age field, but do not
choose numerical values until the approved source/version review
and control timing are resolved. If an essential covariate cannot be
verified, retain the current hold; an age-unadjusted analysis would
be a separately justified prospective estimand, not a silent
fallback.

[Aref-Eshghi 2017, PMID 28933623](https://pubmed.ncbi.nlm.nih.gov/28933623/)
reports an additional molecularly classified cohort and evaluates
the existing GSE97362 cases/controls as external data. No distinct
open raw deposit for its own cases was verified in this targeted
search. [Aref-Eshghi 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7058829/)
explicitly lists the existing GSE97362/GSE116300 sources among its
available inputs and describes restrictions on other data. No
new independent sample count inferred.

[Wang 2026, PMID 42134323](https://pubmed.ncbi.nlm.nih.gov/42134323/)
remains major classifier/cross-technology prior art. The PubMed
record identifies PMC13277684 and a reported release date of
4 December 2026, but the full-text endpoint could not be accessed
in this check; no new dataset rights or cohort overlap decision.
[Zabudskaya and Ryzhkova 2026, PMID
43027742](https://pubmed.ncbi.nlm.nih.gov/43027742/)
is a new review of Kabuki episignatures and interpretation limits,
not a new independent measured cohort. Keep the P1 focus on
adjusted effects, independently frozen transfer, uncertainty and
failure boundaries rather than another classifier.

The [EpiSignaLR 23 October 2026
preprint](https://www.medrxiv.org/content/10.64898/2026.10.21.26366070v1)
declares deidentified sequencing study inputs and a public repository
with training data. The GitHub public tree at
[`6615cce4b48ecf1fe4bbaf3fca369a23eb263e7f`](https://github.com/millerlaboratory/EpiSignaLR/tree/6615cce4b48ecf1fe4bbaf3fca369a23eb263e7f)
was actually listed: tree 77b4dedd3463d05fb00d6dab0afc84acb0b02961,
34 files, repository licence metadata MIT, README blob
5e356774ea0c16ba851b9a7fa479210b61c65faf. Kabuki model directory
lists a 24917-byte DMR panel, 3706-byte metadata, 5165-byte model,
6912-byte training CSV and 1055-byte LOO-prediction file. File
metadata only; do not retrieve individual training rows, deserialize
models or infer per-file data reuse permission from the code licence.
Indexed preprint results describe a mixed KMT2D/KDM6A Kabuki
cohort and compare with reused GSE97362. Full preprint PDF retrieval
failed (only indexed passages and landing page were accessible);
this is a conditional cross-technology/prior-art lead, not an
admitted KMT2D-only E3 cohort. Reconcile rights, assay coverage,
molecular subset, biological overlap and actual fit only if a
selected later estimand requires it. No change to the HM450
critical path or T06 deferral.

### Required decisions, not a software backlog

1. Gate: Molecular source eligibility

   Exact evidence/decision required: Existing versioned source/assay ledger;
   approved reviewer confirms original independent KMT2D classification/LOF
   scope and control role, excludes unsupported or technical records.

2. Gate: Material biological independence

   Exact evidence/decision required: Source-supported distinct
   person/family/specimen grouping and cross-study/control-reuse disposition, or
   a defensible restricted/dependence-aware design. No reidentification, private
   linkage, count-based matching or inferred unrelatedness.

3. Gate: Covariates

   Exact evidence/decision required: Resolve source blood-collection age binding
   and control timing or explicitly re-specify the estimand prospectively;
   confirm actual native-control covariates, full rank and df after QC.

4. Gate: Sample QC

   Exact evidence/decision required: Independent justification and prospective
   assay-level rule/control ranges, preserve actual failures and distinct
   feature rules; approve environment and actual source QC before analysis.

5. Gate: Institutional determination

   Exact evidence/decision required: Use the revised existing written-decision
   packet, actual responsible institution, ethics/consent route, secure approved
   environment and release conditions.

6. Gate: N1/E2/E3

   Exact evidence/decision required: After the above: refresh analysis-specific
   searches, freeze exact eligible study roles, QC/missingness, contrasts,
   families, negative controls, commands and uncertainty; do not inspect
   held-out outcomes. E2 then independently admitted E3; if none qualifies
   retain benchmark/hold.

No new patient data, clinical analysis, scientific status or N1
freeze. The completed technical scale increment is
[archived](../../conductor/archive/t07_qc_named_scale_20261205/index.md).

### 5 December — independent QC comparator and additional relevant prior art

[Published HM450 MethylAid method and bounded execution
candidate](t07-methylaid-comparator-2026-12-05.md) provide a concrete
independent sample-quality check rather than a new arbitrary cutoff. Its native
minfi-derived detection fraction uses P<0.01, not pOOBAH. Keep source defaults,
exact metric semantics, independent observation validity, original 95%
combined-fraction failure, and prospective policy selection separate. The
bounded technical comparator was subsequently received through PR #107,
including native receiving run 47523134598 and strict receiving run 47523134590;
see the dated receipt. Scientific policy selection and actual cohort QC remain
pending; no new cohort.

[Giuili et al. 2023](https://doi.org/10.1007/s00439-023-02609-2) reuses GSE97362
and describes an additional single Kabuki case among an external EPIC testing
set. It has already compared six normalizations and CpG/DMR classifiers,
including missing-feature robustness. Its aggregate description labels ages for
the Kabuki training groups as sample-collection age; that is secondary-source
semantic corroboration, not resolution of the exact original label/value
discrepancy or control timing. No individual rows or additional raw cohort files
retrieved, independent case count or new open E3 arm established. A targeted
prior-art lead only; retain the HM450-first effect/uncertainty and frozen
transfer objective rather than claim generic DMR classifier novelty. All source
and institutional gates remain.
