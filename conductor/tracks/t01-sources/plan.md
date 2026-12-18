# T01 — initial intake and remaining admission work

The [11 December reconciliation][t00-t01-receiving] receives all
seven recorded milestones for the selected40 HM450 comparison and records
the completed CpG benchmark. Additional-disease, phenotype-consumer and
reference-product tasks are activated by a named use, not treated as missing
prerequisites of that completed route. Historical decisions below retain
their original scope.

**10 December status:** selected40 admission is complete for the exact
canonical first-CpG route; broader source and consumer work remains open.
The newly completed items below are scoped to that frozen route, as
received in the [canonical history][canonical-history]. New sources or
changed methods repeat their applicable checks.

- [x] **T01.01a:** Build an initial accession register, including paired
  platform references and explicit prior-use edges. This is a seed inventory,
  not an exhaustive count of rare-disease cohorts.
- [ ] **T01.01b:** Extend and qualify the inventory as each additional disease
  is selected.
- [x] **T01.02a:** Qualify five initial gene-defined MONDO/OMIM disease mappings
  and pinned HPO/HPOA coverage from actual source bytes; see [ontology
  receipt](../../../research/qualification/ontology-source-receipt.md).
- [ ] **T01.02b:** Apply those mappings to eligible participant/assay records
  and validate the actual selected library/consumer semantics; preserve original
  diagnosis/mechanism, exact/broader predicates, obsolete IDs and explicit
  unmapped status. Disease-level HPO remains separate from participant
  observations. A reference dictionary or tissue/cell context report does not
  complete patient-level qualification.
- [x] **T01.03a:** Retrieve initial three series/sample metadata and record
  aggregate diagnostic/control/assay categories.
- [x] **T01.03c:** Curate source roles, molecular categories/crosswalk limits,
  native controls, technical array links, missing covariates and explicit
  study-data reuse; replay the 341-record KMT2D review inventory through the
  existing contract. [Actual source
  receipt](../../../research/qualification/t01-cohort-curation-2026-11-23.md):
  257 held, 84 review-scope exclusions, zero admitted at that historical
  cutoff. Later selected40 admission is separately received under T01.03b.
- [x] **T01.03b:** Freeze the actual molecular subset, participant/control
  independence and covariate-complete analysis manifest. The canonical
  `2c115de6` / `b58b8eda` selected40 route is received at the accepted
  source-reported independence tier; unavailable identifiers stay unknown.
  This does not admit all clinically labelled Kabuki cases.
- [x] **T01.04:** Map verified prior studies to datasets and revise the
  platform/network novelty claims; retain unverified edges explicitly.
- [x] **T01.05a:** Download GSE97362, GSE116300 and GSE218186 raw archives;
  record exact byte counts/SHA-256, TAR structure, paired channels and IDAT
  headers.
- [x] **T01.05b:** Perform scientific sample/probe QC with the selected
  qualified preprocessing route. The canonical selected40 decision is
  received; all 17 numerical flags remain. Qualify new sources when selected.
- [x] **T01.06a:** Review source use/distribution notices and document the
  institutional exemption/review route.
- [x] **T01.06b:** Record the owner's 8 December confirmation that an
  institutional determination exists and current use is to continue. The
  [current-use
  confirmation](../../../research/source-access-ethics.md#8-december--owner-confirmation-for-current-use)
  satisfies this institutional requirement for existing use without another
  document or reference request. Scientific admission, source conditions and N1
  remain separate; changed uses are not automatically included.
- [x] **T01.07a:** Execute a bounded PubMed/OpenAlex/Europe PMC prior-art review
  and create the weekly literature watch.
- [x] **T01.07b:** Execute and freeze analysis-specific N1 immediately before
  E2/E3. Canonical protocol `86911df6` and all three model-specific record
  pairs were frozen at 07:25:28 UTC and independently received before fitting.
  Later source/protocol work does not alter those original records.
- [x] **T01.08a:** Reuse the existing HF full MONDO snapshot and official
  HPO/HPOA release; actual bytes and hashes match official release metadata.
- [ ] **T01.08b:** Qualify selected Orphadata/MedGen or other products when an
  actual crosswalk or analytical consumer needs them; retain
  product/release/hash, rights and primary assertion provenance. Existing
  MONDO/HPO Orphanet crossrefs are not independent Orphadata qualification. Do
  not make optional references universal prerequisites.
- [x] **T01.09a:** Qualified the bounded `ontology-context` consumer in
  [PR #23](https://github.com/edithatogo/rare-omics-atlas/pull/23): actual
  deterministic replay of 2,532 public catalogue memberships, five disease
  references and 17 curated mappings to eight active Uberon/CL terms. Source
  hashes, exact/broader/related/ambiguous/unmapped/unreported coverage, negative
  tests, strict/hook/hosted checks and independent review passed. The original
  catalogue is unchanged; no assay diagnoses or participant phenotypes are
  assigned. See the [receiving
  receipt](../../../research/qualification/ontology-context-2026-11-24.md);
  parent admission remains open.
- [x] **T01.09b:** Qualify only the selected analysis's required manifest/build
  and gene/region reference joins, then pathway, transcript, SO or regulatory
  annotations when a concrete consuming estimand requires them. The bounded
  five-gene HGNC binding is implemented and tested through the existing
  `ontology-context` consumer; batch C2 links its actual evidence and remaining
  receiving gates. The selected first-CpG HM450 assets are qualified;
  platform/build/transcript extensions activate only for their actual consumer.
  Follow the [resource
  priorities](../../../research/resources-hosting-reuse.md#ontology-and-annotation-priorities)
  for evidence, protein, reaction/metabolite and cross-species extensions. Each
  selected source needs a consumer, rights/version/hash receipt and actual
  mapping/coverage test; more sources alone are not scientific acceptance.
- [x] **T01.10a:** Assess per-source and per-artifact HF eligibility in the
  rights register.
- [x] **T01.10b:** Receive file-specific review and immutable publication for
  the current registered selection. [PR #203](https://github.com/edithatogo/rare-venomics/pull/203)
  receives all 30 registered input releases, including the three original
  Kabuki archives already received through T09. Future objects repeat their
  own notice, disclosure and hosting review; this is not blanket admission
  or a redistribution grant for held originals.

The [ontology-context receipt, updated 25
November](../../../research/qualification/ontology-context-2026-11-24.md)
records verified Uberon/CL/Reactome source bytes, accepted Rust catalogue replay
and the separately received native synthetic Reactome operation. T01.09a is
complete for metadata context; T01.02b and additional selected consumers
retain their own qualification. T01.09b is now complete for the canonical
first-CpG HM450 assets only. Merged-main verification is
recorded separately in the receipt. No clinical admission or demonstrated
ontology benefit follows from source or synthetic tests. T01.05b retains its
scientific admission scope. The bounded canonical negative-control correction
in [PR #24](https://github.com/edithatogo/rare-omics-atlas/pull/24) passed
technical qualification; its unrelated fixture failed the historical,
unaccepted 95% proposal. That proposal is not a cohort-admission threshold.
The selected40 QC, assay adjudication and primary M receiving below are now
complete at their stated technical scopes. Separate canonical scientific
admission is now received; its record does not change those no-fit receipts.

## Next executable batches

The T01 owner takes these in order, using the [shared execution
rule](../../tracks.md#executing-one-ready-batch). Continue current use under the
[owner-confirmed institutional
determination](../../../research/source-access-ethics.md#8-december--owner-confirmation-for-current-use).
Source reconciliation, scientific QC and protocol qualification retain their own
evidence requirements. None of these rows admits a patient cohort by
implication.

**Completed bounded increment, 23 November 2026 Australia/Brisbane:**
[T01a](../../archive/t01a_sample_contract_20261123/index.md) reconciles all 341
public assay IDs and provides the strict local declaration command. Its
synthetic and CLI tests, independent review and all 34 combined strict checks
passed before archive. The actual input is entirely held. T01.03b and T01.02b
retain their scientific/consumer scope and remain open.

1. Batch / existing tasks: A: T01.01b / .03b, resolve the selected analysis
   declarations

   Inputs and action: Receive the [T01a source
   receipt](../../../research/qualification/t01-sample-contract-2026-11-22.md),
   the committed catalogue, rights register and original study supplements.
   Start with GSE97362 11+11 native discovery; published Table S2a independently
   establishes all 11 source molecular diagnoses by exact study-label joins. Use
   the [versioned source molecular decision
   replay](../../../research/qualification/t01-molecular-decision.md), including
   source classification, exact evidence locator, original input and decision
   hashes. No new variant adjudication is needed. Use published
   recruitment/provenance when adequate, without seeking extra private
   identifiers; resolve material specimen/family/overlap and control-origin
   uncertainty or specify a defensible restriction/sensitivity. Review GSE116300
   and GSE218186 separately only as candidate replication. See [24 November
   first-science
   receipt](../../../research/qualification/t01-first-science-2026-11-24.md).
   Review evidence for donor–specimen–assay links, molecular subset, native
   controls and available covariates. Preserve exact source references and
   unknowns; do not derive participants from assay counts or infer private
   identities.

   Output and acceptance: Local
   `data/silver/cohort-admission/<analysis-id>/declared-samples.json` using the
   implemented contract, with source-bound covariate/exclusion evidence as
   required by the chosen analysis. Unknown identities remain null and
   unresolved declarations remain held. Every curated value must have an actual
   source; assay-set agreement alone cannot resolve participant reuse.

2. Batch / existing tasks: B: T01.02b / .03b, run the implemented structural
   review

   Inputs and action: Run `cargo +1.95.0 run --locked --manifest-path
   tools/catalogue/Cargo.toml --bin sample-contract -- --input
   data/silver/cohort-admission/<analysis-id>/declared-samples.json`. Preserve
   stdout and exit status locally. Inspect repeated participant/specimen and
   cross-partition/role reasons; source URL/hash syntax is a declaration, not
   verification. The T01a tests already exercise negative and synthetic
   boundaries; extend only for a concrete new supported case.

   Output and acceptance: Deterministic `ready_for_review` / `held` / `excluded`
   report with public assay identifiers and reasons. Exit 1 rejects invalid
   input; exit 2 holds unresolved or entirely excluded inputs; exit 0 means
   structural readiness for source review. Every result keeps scientific
   admission false and participant count unknown. Code changes require the
   existing Rust tests and full strict entry point. Clinical/source review
   continues independently of structural success.

3. Batch / existing tasks: C1 (complete): T01.09a, public catalogue context

   Inputs and action: Accepted in PR #23; repeat this bounded qualification only
   when its inputs or code change. Consume the committed assay catalogue,
   `research/registries/initial-disease-crosswalk.tsv` and curated source-bound
   Uberon/CL mappings with `ontology-context` in the existing Rust crate. Verify
   the exact selected term IDs, active/obsolete status, source literals and
   mapping predicates. Test ambiguous/unmapped/unreported inputs,
   duplicate/conflicting mappings and deterministic output.

   Output and acceptance: Separate context report with input/source hashes,
   disease reference dictionary, tissue/cell mappings and coverage. All patient
   phenotype/admission claims remain false and independent-participant counts
   unknown. Record actual CLI/tests, strict checks and limitations before
   marking complete; a source-qualified mapping does not establish statistical
   benefit.

4. Batch / existing tasks: C2: T01.02b / .08b / .09b, selected analysis
   references

   Inputs and action: Use the implemented bounded five-gene HGNC binding through
   the existing [`ontology-context` CLI](../../../tools/catalogue/README.md),
   whose historical mode is preserved. Require exact Approved HGNC
   ID/current-symbol joins; retain aliases and Entrez/Ensembl crossrefs as
   source assertions. Subsequently qualify only the platform/build/transcript
   and pathway or regulatory assets required by the selected consumer.

   Output and acceptance: The [HGNC
   receipt](../../../research/qualification/hgnc-context-2026-11-25.md) records
   byte-qualified 2026-10-06 archives, passed focused tests and actual five-gene
   replay with unchanged historical output; its receiving section records the
   separate strict/hook/hosted acceptance status. The reference-only component
   does not complete T01.09b, qualify Ensembl transcripts/builds or gene
   mechanisms, assign patient phenotypes, or admit an analysis. Later selected
   annotations retain mapping coverage, retired IDs and update diffs; unneeded
   references remain deferred.

5. Batch / existing tasks: D: T01.05b / .06b, admission

   Inputs and action: Use the owner-confirmed institutional determination for
   current use and receive the exact preprocessing/QC contract from T07.02.
   Execute that qualified technical QC on the selected authorised local inputs,
   recording command, feature/sample exclusion reasons and input/output hashes.
   Reserve clinical replication effects as specified at N1.

   Output and acceptance: Local sample/probe QC tables and a cleared admission
   decision: selected / held / excluded per cohort, with exact remaining
   reasons. Molecular subset, independence, estimability, rights and QC must
   satisfy the specification. The institutional requirement is satisfied for
   current use; no additional institutional document request blocks this batch.
   Scientific admission and N1 still require their own evidence.

6. Batch / existing tasks: E: T01.07b, hand off to T07.02b

   Inputs and action: Repeat the analysis-specific sources/queries required by
   `research/novelty-priority-protocol.md`; combine batch A–D evidence with the
   chosen method contract.

   Output and acceptance: One immutable versioned N1 receipt in the consuming
   track, naming discovery/replication roles, contrasts, features, covariates,
   negative controls and decision. This prepares T07 qualification; it does not
   run T02.

The validator's exact fields, exit codes, tests and actual held source replay
are in the [T01a
receipt](../../../research/qualification/t01-sample-contract-2026-11-22.md).
Reuse that boundary; no new database, orchestration service, scoring framework
or generic model API is needed.

### Catalogue replay or refresh, only when the batch requires it

Run the existing catalogue command from `tools/catalogue/README.md` with
`--offline` and an integrity-valid local cache for a replay. For a new source
snapshot, choose a **new dated output directory** and use `--refresh`; never
overwrite the 2026-11-22 snapshot. Require zero failed records and inspect the
summary's series memberships versus distinct assay accessions. Neither value is
an independent-participant count. A missing cache is not an offline pass, and
catalogue success does not satisfy batch D.

### Blocker ownership

The T01 owner resolves source/identity/annotation questions through the cited
records; the owner's confirmation records the existing institutional
determination for current use; the T07 owner owns the selected numerical/QC
contract. Record a hold against only the affected accession or analysis. The
optional T09 raw mirror and any unneeded ontology/port are not admission
prerequisites.

### Source follow-up — 23 November 2026

The [aggregate follow-up
receipt](../../../research/qualification/t01-source-followup-2026-11-23.json)
records six bounded public retrieval attempts for the original
GSE97362/GSE116300/GSE218186 publication material: **zero usable new
supplement/PDF files and zero new named assay-to-paper joins**. API/server
errors, two browser-challenge HTML responses and a publisher HTTP 403 were
retained locally. One candidate publisher download URL remains unverified; its
HTTP 503 does not establish file existence or access policy. The aggregate
projection retains the original receipt SHA-256 and primary URLs without
publishing response files or ephemeral tool citation IDs.

The GSE116300 article distinguishes **27 sequenced probands, 36 described
case/control arrays and 38 QC-passing samples used for ancestry principal
components**; not all 38 belong to the analytical set. GEO contains 29
case-labelled assays, 9 controls and 6 case-parent assays. Agreement between the
38 nonparent assay count and the paper's QC count does not establish a named
join or identify the two additional case-labelled assays. The `KS`/`PAT`
crosswalk remains unresolved.

The prior declaration and structural-review files were rechecked against their
recorded hashes: **257 held, 84 KMT2D-review-scope exclusions and 0 ready for
review remain unchanged**. No participant count, molecular eligibility,
biological independence or scientific admission was inferred. T01.03b stays
open. The T01 curator resumes the affected joins when valid original source
material supplies an explicit sample/variant bridge; participant/specimen,
overlap and required-covariate holds remain until their own evidence is
available. Independent preprocessing/QC qualification may continue.

## Receiving record

### Identity and covariate increment — 23 November 2026

The [new aggregate source
receipt](../../../research/qualification/t01-identity-covariates-2026-11-23.md)
retains three fresh official series texts and exactly reconciles all 341 assay
IDs. GSE116300 explicitly describes 27 probands plus two clinic recruits later
dropped as non-KS; the two are still not named in an assay crosswalk. Ten
existing
exact GSE97362 Table 2/GEO description joins gained inheritance provenance (two
de novo, eight inherited), with no new participant/parent/specimen link.

Covariate availability is now recorded by existing review role: 68 candidate
cases have 37 numeric ages and 61 recorded sexes; 189 source controls have 124
numeric ages, one explicit missing age and 134 recorded sexes. The native
GSE97362 11-case/11-control discovery comparison has age and sex supplied for
all
22 assays, while molecular eligibility, identity, independence and design remain
held. No values were imputed or inferred from methylation.

The declarations remain 257 held, 84 review-scope exclusions and zero
ready/admitted. First receive the selected GSE97362 discovery comparison using
the
source molecular and design evidence; resolve material control provenance and
independence, then apply batch A/B's existing structural review. No contemporary
variant reclassification is an analysis requirement. See [receiving
issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15). The
separate native QC v2 technical pass does not
clear those identity, covariate or institutional requirements.

Owner/integrator: ChatGPT with parallel source and literature review under
Ponytail. **In progress; initial public intake complete, scientific admission
pending.**

Evidence: [initial source
checks](../../../research/qualification/initial-source-receipt.md), [T01a
source/contract
checks](../../../research/qualification/t01-sample-contract-2026-11-22.md),
[rights](../../../research/dataset-rights.md), [literature
receipts](../../../research/literature/README.md), [platform
review](../../../research/platform-comparison-review.md). All source/header and
structural declaration checks are distinct from statistical QC, cohort
independence and institutional approval.

### 24 November contribution and cohort-extension receiving rule

Apply the [dated analytical gap
review](../../../research/experiment-publication-plan.md#24-november-2026--analytical-gap-and-contribution-review-pre-n1)
under existing T01.01b/.03b/.04/.07b, not a new track. Search for later
assays/phenotypes on existing cohorts as actively as genuinely new cohorts.
Maintain source-established identity and pairing evidence, specimen/time/tissue,
family/reuse, original assay/processing level and original analytical role in
the existing local manifest/source receipt. Separate actual measured/deposited
inputs, source estimates/results, Atlas operations and additional external data;
count participants, specimens and assays separately. Same-person new data may
support paired/longitudinal/cross-modal inference after admission; use grouped
dependence-aware designs, not independent replication. Hold unresolved pairings
only for the claim requiring them. The Sotos 6 exact-title candidates and ADNP
36+57 assay-label mismatch are actual aggregate metadata findings, not
admission. Candidate GSE199836 and additional model/request-only sources are in
[dataset
inventory](../../../research/datasets.md#additional-measurements-and-cohort-reuse--24-november-review);
reconcile the existing rights/edge registers only when source-specific
conditions and roles are evidenced. No new mandatory modality or human-data
cloud access. Current T01 source/control/family/overlap, institutional and
post-QC holds remain; N1 stays draft until required gates are received.

## 25 November — source and institutional preparation

The [primary-study
receipt](../../../research/qualification/t01-identity-covariates-2026-11-23.md#25-november--primary-study-recruitment-and-reuse-reconciliation)
establishes same-center control provenance for the Brazilian study and
publication-level reuse of seven Danish cases, not exact molecular or
participant joins. Retain native contrasts and no double counting. Resolve
material identity/dependence and age semantics, without reidentification or
assumed unrelatedness. The [P1 written-determination
packet](../../../research/source-access-ethics.md#25-november--p1-written-determination-packet-draft-not-submitted)
specifies the candidate review scope and safeguards; no application submitted.
T01.03b, .05b, .06b, .07b stay open. Existing official runner workflow needs an
actual registered target and observed job; no connected Desktop Commander device
was returned at review, and the connector cannot establish runner registration
from the runners endpoint. No new infrastructure or human cohort processing
authorized here.

### 27 November — selected reference consumer

T01.09b receives the T07.03h reference-only candidate in the [native receiving
receipt](../../../research/qualification/t07-native-reference-candidate.md#27-november--pr-27-receiving-reconciliation-and-full-eligible-reference-candidate):
full native HM450 hg38 coordinate and region census, exact historical release
comparison by ID, native hg19 gene-background mapping with
absent/unmapped/multi-gene coverage retained, and a checked native
bounded-memory mapping comparison. No new transcript-level claim, array outcome
or cohort admission. T01.09b remains open until actual output and appropriate
reference review. Existing #28 study-level provenance, institutional draft and
unresolved participant/family/control overlap are unchanged. Rare Disease and
V01 retain distinct scientific gates.

### 27 November — receive source-only #44 handoff and actual reference findings

[PR #44](https://github.com/edithatogo/rare-venomics/pull/44) owns the separate
source receipt/ledger, not these plan paths. Its actual secondary-source bridge
supports nine molecular case descriptions and control-study context, not
participant/specimen/family or cross-study independence. Retained workbook age
is diagnosis age; no sampling-age substitution. Reconcile historical and current
discovery design/covariate semantics and prospective array-position sensitivity
as specified in [N1](../t07-backend-qualification/n1.md). T01.09b receives the
passing bounded 408966-ID coordinate and native gene-mapping result and pending
historical-field audit successor under T07.03h. Retain duplicate anchors,
unmapped and multiply mapped IDs; no inferred transcript mapping or patient
phenotype. Actual admission/QC, institution and official device remain held. Do
not mark T01.09b complete from this reference result or stage unrelated ontology
work.

### 29 November — receive discovery age reconciliation

The [dated source
reconciliation](../../../research/qualification/t01-identity-covariates-2026-11-23.md#29-november--discovery-age-snapshot-reconciliation)
resolves the historical/current discovery variance-factor discrepancy: all 235
assay accessions and the selected 22-assay set agree; role, sex, chip and
position agree, while nine case-age values differ. Both original factors
reproduce from their pinned inputs; replacing only historical ages with current
values reproduces the current design exactly. Preserve the historical receipt
and pin both inputs for any metadata design replay; no source age is selected
for scientific adjustment by this receipt. Current discovery
primary/row/row-plus-column factors are 0.391511539540 / 1.089515830162 /
1.119292623927, with 22/22 leave-one-assay-out contrasts estimable for each.

Primary Table S4 explicitly labels blood-collection age for the discovery cases
and all 11 public case labels join exactly, but its numbers match only 2/11
current GEO ages and 10/11 historical ages. T01.03b therefore still requires
reconciliation of these values with the primary collection-age field, control
timing and material dependence/control provenance before scientific admission.
The reason for the source-age differences is unknown; no values are substituted.
T01.05b/.06b/.07b remain open. This source-only receipt changes no declarations,
QC or admission decisions and does not freeze N1. T07 consumes the dated source
evidence through its existing owner; no T07 method or shared dependency changes
are made here.

### 30 November — historical HM450/EPIC reference preflight candidate

The [reference pin and test
receipt](../../../research/qualification/t01-hm450-epic-reference-preflight-2026-11-30.json)
selects EPIC v1 for GSE218186 (GPL21145), using the same immutable
InfiniumAnnotation revision as the accepted historical HM450 assets. Provider
checksums, declared byte sizes and ordering/coordinate schemas are reconciled,
not a new archive transfer. The existing Python technical qualifier now has a
small reference-only `cross_platform_reference` callable: validate both
positional companion pairs against pins before/after reading, exact unique CpG
identities across platforms, distinguish unavailable anchors, coordinate/strand
conflicts and duplicate anchors. It returns aggregate counts, never scientific
eligibility. Preserve the existing native R reference and its masks separately;
equal historical coordinates do not prove probe equivalence, platform
interoperability, QC or participant independence. Source licence is not
established; no reference redistribution or assay transfer authorised here. Once
appropriate reference use and actual four file bytes are available under an
ignored local directory with HM450 and EPIC subdirectories, use the existing
development environment:

```sh
PYTHONPATH=scripts uv run --project tools/hf-release --frozen --python \
  3.15.2 python -c 'import json; from pathlib '\
'import Path; from qualify_preprocessing '\
'import cross_platform_reference; print(json.dumps(cross_platform_refe'\
'rence(Path("data/'\
'bronze/annotation"), json.loads(Path("research/'\
'qualification/t01-hm450-epic-reference-preflight-2026-11-30.json").re'\
'ad_text())["platforms"]), '\
'indent=2))'
```

Synthetic red/green tests only; actual source-scale census, native EPIC
annotations/masks, transcript mappings, full pinned verification and applicable
device/scientific admission remain open. No changed milestones or new
workflow/dependencies. T01.09b remains open. This prepares T02/T03 without
touching their frozen-protocol decisions.

### 5 December — hosted historical reference census candidate

The owner has directed free standard GitHub-hosted execution where eligible.
The [bounded reference execution
candidate](../../../research/qualification/t01-hosted-reference-census-2026-12-05.md)
reuses the existing historical HM450/EPIC v1 checksum-pinned comparator
and four explicitly published reference tables. Use the focused free
hosted workflow rather than waiting for an owner device or rerunning
unrelated native R tests. Only aggregate counts and resource receipts
leave the temporary workspace; no raw reference redistribution,
cohort input, scientific admission or N1 freeze. Actual hosted result,
review and receiving checks remain required. The native EPIC comparison
and masks/transcript mapping remain separate open T01.09b work.

The actual first hosted job passed on the previous base: 449521 shared
canonical CpGs, 438061 same unique historical autosomal anchors,
742 coordinate conflicts, 56 duplicate anchors, 10662 unavailable
anchors; all four source hashes matched. Observed 7.179 s and
567898112-byte process peak RSS. See the dated receipt above.
Current-base reception, native EPIC and mask/transcript qualification
remain open; this is not selection of a scientific probe set.

### 5 December — selected HM450 replication first

Use the [bounded route and prior-art
decision](../../../research/qualification/t02-replication-route-2026-12-05.md).
GSE97362 and GSE116300 are both GPL13534 HM450; prioritise the latter's source
eligibility as a potential independent same-platform E3. GSE218186 EPIC remains
a conditional next arm. No blanket EPIC/native mask/transcript qualification is
required for an HM450-only admitted contrast. Receive #55's accepted HM450
reference within its scope; #98 is supplementary, not proof of measured
equivalence. Manifest revision plausibly accounts for the 640-shared-site
discrepancy; no new harmonisation engine or historical reconstruction. Resolve
the selected arms' age semantics, control origin, molecular/source assay
mapping, biological units and independent cohort evidence first; all existing
institutional/QC/post-QC and N1 gates hold. T01.09b remains open for actual
selected-use evidence, not a requirement to qualify all future reference
resources.

### 5 December — selected molecular and independence handoff

The [dated QC/admission
handoff](../../../research/qualification/t02-qc-admission-handoff-2026-12-05.md)
consolidates existing evidence and outstanding collection-age,
source-case/assay, participant/specimen/family, native-control and cross-study
independence decisions. No row-level data acquired, declarations changed or
independent replication inferred. The existing written-determination packet
remains unsubmitted; require the actual authorised institutional decision. No
clinical processing or outcome-derived labels.

### 7 December — bounded molecular Silver projection (Phenopackets v2)

Reuse the existing sample-contract and ontology-context consumers, not a new
identity service. The [Phenopackets v2
documentation](https://phenopacket-schema.readthedocs.io/en/stable/phenopacket.html),
[phenotypic
features](https://phenopacket-schema.readthedocs.io/en/stable/phenotype.html),
[biosample](https://phenopacket-schema.readthedocs.io/en/stable/biosample.html)
and [metadata/resource
definitions](https://phenopacket-schema.readthedocs.io/en/stable/metadata.html)
distinguish individual observations, explicitly excluded features, physical
biosamples and ontology versions. The [bounded synthetic receiving
function](../../../scripts/molecular_silver.py)
projects only declared synthetic individual observations with exact reviewed
HPO mappings and explicitly present/excluded assertions. Disease-reference
annotations are not individual observations. Uncertain, unmatched,
unlinked or contradictory assertions remain held in a per-source audit;
repeated concordant assertions produce one feature while preserving source
evidence keys. A Biosample is a declared linked physical specimen, not a
GEO assay/accession. A known absence is not inferred from missing features.
The caller owns actual source and term evidence, active reference version,
specimen linkage and source rights. The exact provided HPO subset is hash
bound; that hash is not the full ontology release hash. No age, genomic
interpretation, variants, diagnosis, clinical identities, input data loader
or scientific admission is generated.

This increment prepares T01.02b and a future T05 consumer without changing
their existing milestones. The existing [ontology-source
receipt](../../../research/qualification/ontology-source-receipt.md)
continues to own the actual HPO/MONDO/HPOA reference pins. A production
Phenopacket export will require actual admitted observations, the official
v2 protobuf/schema validation route and exact source/reference acceptance.
VRS normalisation must use the selected qualified reference and established
GA4GH implementation; do not derive VRS IDs from HGVS string manipulation
or assume the synthetic projection validates variant representation.

Actual local TDD: missing-module RED, then six focused regression tests
passed, including contradictory assertions, disease-reference separation,
unknown mappings, mismatched subject, duplicate evidence/specimens and
bad pins. Python 3.13.5, coverage 7.13.3, command
`PYTHONPATH=scripts python -m coverage run --branch --source=molecular_silver -m
unittest discover -s scripts/tests -p test_molecular_silver.py -q`
followed by `python -m coverage report -m`: 66/66 statements and 28/28
branch outcomes. Only invented individual/specimen fixtures and a fixture
term subset were processed, not the actual HPO release or patient data.
Exact tested blobs b05eaa0ce75f95155deb8032fd41733e0611b3f6 and
16fd93fcdf87d3b52abe2194d9b97f274832c957. No new dependency; Python is the
existing small receiving-script route, not a second Rust catalogue.
Pinned local Ruff/full toolchain unavailable; require current-base hosted
native hook, strict/privacy/dependency/provider checks, independent review
and receiving-main verification. No change to scientific eligibility,
cohort count, source rights, N1 or publication status.

### 7 December — synthetic fixture history correction

The current-base [Strict CI failure
for #142](https://github.com/edithatogo/rare-venomics/actions/runs/47810552731)
reported generic-api-key at test_molecular_silver.py line 93. The
[shared history
diagnostic](https://github.com/edithatogo/rare-venomics/actions/runs/47811350309)
identified exactly one finding, rule generic-api-key, commit
`062456ec3c64ca9c25827e7c88c33bd8eb7acfaf`, line 93; path SHA-256
f2f8f72da099c9b2174bfa49a23387b58c295634b03c8d8fb63464eda27a6269
matches the test path. Diagnostic ZIP 16056411284 was independently verified
SHA-256 a56162b079fd45c78620f1d99d0e7e3adc180af936f6facdc7b651935ceec66a,
CRC valid; all 261 harness tests passed. Inspection establishes an invented
observation identifier, not a credential. Reuse the existing distinct
ABSENT.source_key fixture; no production-code change. Local six tests passed
again, 66/66 statements and 28/28 branch outcomes, Python 3.13.5. The
current-source finding is addressed without suppressing the scanner.

Because full-history scanning includes unmerged remote branches, a simple
follow-up commit would retain the flagged ancestor. The initial offending
commit is not an ancestor of main and no other open PR uses this owned branch.
Re-author the exact current three-path #142 candidate on observed main
`a5c9426b3f347f12f4e146195fe3eb4e8c48c869`, with this one fixture correction and
receipt. Preserve the
original head `b63e6530869fc496aad00f005b6c8e3149f31ae0` and original CI records
in the PR history;
replace only the unmerged PR ref using an expected-head guarded update.
No rewrite of main, other branches, secret rule, ignore list or scan scope.
Require actual clean history and staged privacy gates on the replacement
and receiving main; no scientific or schema-conformance claim.

### 7 December — molecular Silver receiving record

The [bounded engineering
archive](../../archive/engineering_receiving_20261207/index.md)
is the receiving record for #142's synthetic molecular projection and its
consolidated V02 context payload. The final main tree matches the qualified
candidate and receiving CI passed; the earlier source, fixture correction
and failed-run records remain intact. The projection preserves
the fixture HPO-subset identity and individual-versus-disease-reference
boundary. T01.02b, source/specimen independence, actual reference/schema
qualification, institutional determination, QC, cohort admission and N1
remain open; no patient or production Phenopacket acceptance is implied.

## 8 December — actual selected cohort/covariate receiving candidate

[Fresh five-source replay and prospective source
policy](../../../research/qualification/t01-cohort-resolution-2026-12-08.md)
receives all 279 HM450 source-assay dispositions, 40 selected held candidates,
20 molecular-source case joins, 20 native control roles and 11 explicit
case blood-collection age joins. Nine discovery GEO ages disagree; nine
Brazilian diagnosis ages are retained separately and excluded from sampling
age adjustment. The new private candidate manifest reuses the existing
source receivers and bounded workbook reader. No raw IDAT outcomes are read.
Source-reported distinct recruitment is a bounded scientific judgement with
known limits; unavailable private person IDs are not a universal hold.
Actual duplicate/QC checks, post-QC design, production-method qualification
and N1 remain open. The current-use institutional decision is already received.
Only aggregate receipts enter Git; private covariate/source rows remain outside
public storage. Exact-head hosted acceptance is still required for the new code.

## 8 December — source identity and developmental evidence follow-up

[Age/QC panel and actual source
preflight](../../../research/qualification/t02-age-qc-panel-2026-12-08.md): five
source hashes and 80 channel references verified; no verified longitudinal
participant/timepoint linkage. Private full gzip/IDAT integrity preflight
candidate, exact byte duplicates flagged for adjudication, no inference of
identity. Preserve source-reported age matching and uncertainty; additional
cohorts require source access and separate role/independence decisions. No
admission.

## 8 December — maximalist Bronze source wave

[Twenty candidate source series and 33 exact proposed
files](../../../research/qualification/bronze-methylation-acquisition-2026-12-08.json)
(six extra catalogue accessions, fourteen earlier sources), existing three
original archives retained. Run existing Rust catalogue with explicit extras;
bounded hosted read-only exact public-source byte qualification, then separate
reviewed rights/hosting decision and exact manifests. [Cross-measurement
integration](../../../research/qualification/cross-measurement-integration-2026-12-08.md)
preserves original counts and coordinate/chemistry provenance. No scientific
admission or unreviewed raw publication. All 40 primary candidates remain held.

## 8 December — receive exact 33-file acquisition

[Normalized
receiving](../../../research/qualification/bronze-methylation-receiving-2026-12-08.json)
verifies 20 source series and 33 files, 27.825 GB of ephemeral source transfer;
actual output publication separate. [Ponytail
receiving](../../../research/qualification/ponytail-bronze-receiving-2026-12-08.md)
and [first-wave exact
notice](../../../research/releases/2026-12-08-methylation-originals-wave1/NOTICE.md)
register only two source-specific unchanged original archives; other 31 pending
exact release review. No N1 or production QC change. Do not refetch the complete
portfolio merely to regenerate hashes.

## 9 December — received platform ancillary identity and next bounded archive wave

[Source-specific receiving and release
review](../../../research/qualification/bronze-platform-source-release-review-2026-12-09.json):
all 6 independent official GEO platform objects match all 45 ancillary
occurrences in 18 TARs. Select four exact original source archives (3.347 GB)
using [wave 3
notice](../../../research/releases/2026-12-09-methylation-originals-wave3/NOTICE.md),
stacked after actual wave 2 receipt. No separate manufacturer-only rehosting,
inferred linkage, scientific admission or N1 change. Remaining source files have
explicit dispositions and serial resource bounds.

## 9 December - next bounded original source release

[Wave-four exact source
review](../../../research/qualification/bronze-originals-wave4-review-2026-12-09.json)
rechecks nine individual public GEO listings, prior source rights and original
byte/ancillary receipts. Register the nine unchanged archives (3.471 GB) through
the existing publisher and
[notice](../../../research/releases/2026-12-09-methylation-originals-wave4/NOTICE.md),
after actual wave-three receiving publication. Two larger archives, two
GSE132181 matrices and three vendor-only archives retain separate dispositions.
No new linkage, consumer, scientific admission or N1 change.

## 9 December — source publication and bounded method diagnostics received

[#167
receiving](https://github.com/edithatogo/rare-venomics/pull/167#issuecomment-7530754541)
and [#166
receiving](https://github.com/edithatogo/rare-venomics/pull/166#issuecomment-7532893971)
satisfy the preceding publisher and wave-three prerequisites.
[#172](https://github.com/edithatogo/rare-venomics/pull/172#issuecomment-7548428964)
now preserves all nine wave-four original archives, 3,471,267,840 bytes, at
immutable HF `394b1313d1b3195da5df742bd852919ef8a2b1a0`; all 13 release objects
and 21 registered inputs were verified. [#165
receiving](https://github.com/edithatogo/rare-venomics/pull/165#issuecomment-7548747094)
qualifies independent byte/SHA-256/full-gzip identity for six official platform
objects matching all 45 ancillary occurrences in 18 TARs. Manufacturer rights
and each source's release disposition retain their existing scope; neither
reference identity nor storage supplies scientific admission.

The [8 December source
replay](../../../research/qualification/t01-cohort-resolution-2026-12-08.md) has
received all 20 molecular-source case joins, 20 native-control roles and
selected array/channel references. The current-use institutional determination
and source-reported distinct recruitment/no-known-overlap assessment are
received. Preserve unknown person/specimen/family fields and the stated evidence
tier; no generic private-ID requirement is added.

The [#161 current-base
diagnostic](https://github.com/edithatogo/rare-venomics/actions/runs/48284863007)
checked all 279 HM450 pairs/558 complete channel streams with zero exact
decompressed channel or pair duplicates. This supersedes the earlier unexecuted
full-archive integrity statement only. The [bounded receiving
archive](../../archive/source_method_receiving_20261209/index.md) records the
qualified candidate, unchanged receiving tree and actual receiving checks. The
diagnostic did not consume the private selected manifest or perform assay/probe
QC. All 40 selected candidates remain held for the manifest-bound production QC
invocation, actual QC/exclusion and post-QC design receipts,
selected-method/workload acceptance and final N1. T01.03b/.05b/.07b and parent
status remain open.

## 10 December — actual selected-cohort QC and initial review

The [private execution
receipt](../../../research/qualification/t01-selected40-qc-execution-2026-12-10.json)
supersedes the earlier selected40 invocation-pending statement. All 40
selected assays completed the qualified native route with zero failed
attempts. The selected 80 channels passed CRC and exact binding checks; the
outputs retain all 408,966 probe rows per assay and their original validity
masks and reasons.

The [initial independent assay
review](../../../research/qualification/selected40-initial-assay-adjudication-v2-2026-12-10.md)
received every output and recorded 23 retain for subsequent technical/design
review, 17 hold (14 HC only and three BS plus HC), and zero exclude. Retention
is not sample admission. The separate control-component investigation uses
opaque technical inputs without source, disease-role or design-consequence
joins; the original decisions remain frozen until a separately retained
addendum.

The [initial structural design
review](../../../research/qualification/t01-initial-post-qc-design-2026-12-10.json)
also actually ran. Its exit 2 means a completed held outcome: both studies
were reviewed and neither is ready for primary receiving. Final adjudication,
the resulting post-QC design, selected production consumer qualification and
N1 remain open. T01.03b/.05b/.07b and the scientific parent remain open; no
effect estimation occurred.

The current-use institutional determination and the [owner research-use
decision](../../../research/qualification/t00-rights-reconciliation-2026-12-10.md)
are received. Source access/integrity and exact public-distribution conditions
remain source-specific; no new general institutional or research-use
permission is required for the existing scope.

The separate [control-component
export](../../../research/qualification/selected-qc-2026-12-10-control-components-aggregate.json)
is also complete: all 40 assays, all 848 canonical control rows per assay, all
200 screening-score comparisons with zero residual, and byte-identical
original screening files. The unchanged flags and thresholds remain in force.
One launcher setup failure occurred before R and is retained; there were zero
failed assay exports. Independent adjudication of these component signals is a
separate decision.

## 10 December — control-informed adjudication and actual design received

The [separately frozen assay addendum](../../../research/qualification/selected40-component-assay-adjudication-addendum-v2-2026-12-10.md)
now retains all 40 assays for subsequent technical/design review, with zero
holds or exclusions. All 17 original numerical flags and the initial 23/17
review remain preserved. The independent decision uses native control
responses and background separation, not a new numeric override, a 95%
combined-valid-M gate or disease/design/effect consequences.

The [direct original staining supplement](../../../research/qualification/selected-qc-2026-12-10-raw-staining-aggregate.json)
received all 320 address-channel rows. All 44 native unavailable staining cells
map to original Mean=0/NBeads=0; positive controls remain explicitly unavailable
for 13 assays. No zero was imputed as a measured signal or conversion fraction.

The [actual subsequent design invocation](../../../research/qualification/t01-component-post-qc-design-2026-12-10.json)
exited zero. [Independent source and matrix receiving](../../../research/qualification/selected40-post-qc-design-independent-review-v2-2026-12-10.md)
reconstructed all 126 full and leave-one-out matrices and matched every reported
field. Those omission checks rebuilt observed factor levels. The 11+11 and 9+9
full primary models have rank/residual-df 7/15 and 6/12; the original 22/22 and
18/18 rebuilt-level primary readiness is not fixed-column readiness. Both
Brazilian position sensitivities are full-sample ready but each retains one
nonestimable omission out of 18. The separate fixed-column result below retains
the additional discovery fragility without changing assay dispositions.

[PR #195](https://github.com/edithatogo/rare-venomics/pull/195) is the sole
accepted private M/design implementation path after identical duplicate #196
was closed. The fresh integrated design `0fa72b4d` and primary no-fit M receipt
`b62ca362` have now completed against the unchanged `b86587b0` assay decisions.
[Independent receiving](../../../research/qualification/selected40-primary-m-independent-review-v2-2026-12-10.json)
checked all 16,358,640 literal M/NA cells and 817,932 study-feature audit rows.

The [independent fixed-column review](../../../research/qualification/selected40-fixed-column-loo-independent-addendum-2026-12-10.json)
of the same six sealed `b86587b0` / `0fa72b4d` designs reports discovery
readiness of 21/22 for primary and 20/22 for each position model; replication
readiness is 18/18 for primary and 17/18 for each position model. The discovery
case contrast remains estimable in all 22 omissions despite the rank failures.
Exact rational and SVD checks agree across all 126 full/omission matrices.
These are structural diagnostics, not effects or a new sample-exclusion rule.

The interrupted first primary attempt and the later
[array-row native exit 137](../../../research/qualification/selected40-array-row-M-failed-attempt-2026-12-10.json)
remain preserved; no row-plus-column M job ran on this `b86587b0` lineage.
Its candidate receipts retain false admission and effect flags.

## 10 December — canonical admission and discovery history received

The [canonical history][canonical-history] independently receives control
metadata for the separate `2c115de6` / `b58b8eda` lineage. All three no-fit
candidate receipts exist. The final scientific decision `9d94b4e9`, actual
three-model N1/admission pairs and independent receiving `a805cc2c` complete
selected40 research admission under protocol `86911df6` and exact main
`7007811e`. The freeze occurred at 07:25:28 UTC before discovery execution.
Source-reported independence, unknown identifiers and all stated limitations
remain unchanged; no extra institutional or device permission is invented.

Primary discovery completed and was independently received for that model.
Two array-row discovery attempts failed with native exit 137 and unknown
partial-fit state. Row-plus-column discovery was not observed at the receipt
cutoff. All six discovery cells and selections must be received before
replication. This history reports metadata, not effects or selection values.

The old-source admission does not qualify PR202's changed source. Its exact
source/workload receiving and execution binding remain separate. Broader T01
sources, participant semantic consumers and conditional reference extensions
remain open. Preserve the historical 341-assay ledger, original no-fit flags,
all 17 screening flags and both leave-one-out diagnostic conventions.

[canonical-history]: ../../../research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json

[t00-t01-receiving]: ../../../research/qualification/t00-t01-reconciliation-2026-12-11.md

## 18 December — complete HF backup and graph-first medallion order

- [ ] Complete cross-stream Bronze backup on Hugging Face Hub
  (`T09.complete_dataset_backup`), per-modality Silver Parquet feature tables
  (`T08.silver_feature_lake`), and Layers 0–2 of the Layered Hybrid GraphRAG
  (`T08.layered_hybrid_graphrag`) with zero local retention before scaling
  automated factorial analyses: see [the GraphRAG and factorial
  track][t08-graphrag-t01].

[t08-graphrag-t01]: ../t08-graphrag-factorial/index.md
