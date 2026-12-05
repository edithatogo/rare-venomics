# T02 — QC and source-admission handoff (pre-N1)

5 December 2026; prospective decision, no individual-level inputs or
disease outcomes inspected. Retain the [same-platform-first decision](t02-replication-route-2026-12-05.md)
and [unfrozen N1](../../conductor/tracks/t07-backend-qualification/n1.md).

## Independent technical QC receiving

PR [#102](https://github.com/edithatogo/rare-venomics/pull/102) merged
`f275332226d85166a696ba4b3316353183d5f45a` with exact tested tree `5f96ecb0a77b6a92ee9156611fb775ae8332ceac`.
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
[SeSAMe supplemental vignette](https://zhou-lab.github.io/sesame-docs/v1.14/supplemental.html)
support separate static masks and observation-specific out-of-band
detection, with documented pOOBAH default 0.05.
[Maksimovic et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC4916993/)
separate sample quality/control assessment from probe filtering
using minfi's different negative-control estimator.
[Improved filtering by detection p-values](https://pmc.ncbi.nlm.nih.gov/articles/PMC6346546/)
emphasises estimator and cutoff. A recent [EPIC MVP preprint](https://doi.org/10.64898/2026.04.22.26351491)
reports 96% pOOBAH call rate and a separate probe rule; this is
not peer-reviewed evidence for the exact HM450 paediatric combined
usable-M threshold. [Sobreira et al.](https://doi.org/10.1038/s41431-017-0023-0)
used minfi detection, not pOOBAH. Do not transfer thresholds across
different estimators, denominators, tissues and platforms.

| Level | Proposed rule and limit |
|---|---|
| File/assay identity | Exact source/hash, paired-channel identity, supported canonical controls, unambiguous unit; hold required missing/inconsistent evidence. |
| Static reference | Keep qualified native autosomal recommended-mask denominator; disposition duplicate anchors separately for regions. No post-failure denominator shrinkage. |
| Measurement | Min beads 3, finite in-range pOOBAH <=0.05, valid processing masks and finite interior beta for M; no clipping, imputation or conversion of NA to zero. Technical rule, not clinical validation. |
| Sample review | Report separate detection-only failure and missing-p fractions, bead/address, processing mask, endpoints/nonfinite, composite usable fraction, intensity/channel/dye/GCT and canonical controls. Preserve marginal and exclusive counts, pre-outcome adjudication. |
| Sample policy | Preserve proposed >=95% combined eligible usable-M threshold and historical rejection (89.59%). It is NOT the detection-only call rate. Independent assay/control limits and prospective adjudication still needed; no retrospective relaxation. |
| Primary features | Complete finite eligible M across retained samples per study/contrast; complete native moderation and BH family. |
| Sensitivity | >=80% valid observations in each arm, full rank, estimable case and >=5 residual df; independent declared family, no imputation or rescue of selected p-values. |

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
The public [GSE116300 series](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)
and original article describe phenotype-led recruitment across
multiple causal genes, technical standards and parental/age-matched
controls. A phenotype label, truncating string alone or methylation
signature is not independent P/LP evidence. Use source-established
molecular classification and exact source-assay binding; no new
variant reclassification.

| Candidate role | Supported evidence | Outstanding gate |
|---|---|---|
| GSE97362 proposed discovery 11+11 | 11 source KMT2D LOF label joins; 22 assay keys and two source design replays | Participant/specimen/family units, native controls, collection age, QC and post-QC rank |
| GSE116300 proposed replication 9+9 | Same-centre controls, nine molecular descriptions; 18 held | Exact eligible case-to-assay mapping; own unrelated native controls, exclusion of parental/technical and unsupported diagnoses; cross-study participant/control/family independence |
| GSE218186 conditional | EPIC v1 role; reported seven-case publication reuse | Separate exact unit/overlap evidence, native controls and EPIC method/mask qualification |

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

The existing [written determination packet](../source-access-ethics.md#25-november--p1-written-determination-packet-draft-not-submitted)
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
