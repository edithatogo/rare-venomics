# T06 — task-level execution plan (source feasibility assessed; modelling held)

- [ ] **T06.01:** Start with GSE261305 for complement disease and PXD003403
  venom proteins; verify genetic subsets and whether CVF identification is
  quantitative.
- [ ] **T06.02:** Inventory pre-existing complement models, species-specific
  validity, venom concentration/kinetics and published experimental
  observations.
- [ ] **T06.03:** Check identifiability and specify a simple model against
  existing quantitative evidence. Assess diffsol for ODE/DAE, rebop for reaction
  jumps, or differential-equations for a required SDE, with Julia Catalyst/SciML
  reference/fallback. Public solver/SBML tests and biological perturbation
  validation are separate requirements.
- [ ] **T06.04:** If data permit, freeze a genotype-by-toxin prediction and
  compare with independent functional observations; otherwise retain feasibility
  hold.

## Feasibility-first batches

1. Order / tasks: A: .01 / .02

   Input and action: Read the source API records, original study methods and
   actual file inventories for GSE261305/PXD003403. Record species, host
   genotype/subset, venom identity, measured quantities/units, exposure
   conditions and available kinetic observations. Check existing models before
   selecting a solver.

   Output / acceptance: `feasibility.md` in this track with exact
   references/hashes and a source-to-parameter table. Missing quantitative
   exposure or independent functional observations stays explicitly unknown; a
   protein identification is not a reaction rate.

2. Order / tasks: B: .03

   Input and action: If A permits an identifiable question, freeze `n1.md` with
   parameter bounds, equations, units, independent observations and rejection
   criteria. Select an existing solver and a reference; record its actual
   command. Run its applicable small analytic/conservation cases before any
   biological comparison.

   Output / acceptance: A bounded synthetic model/fixture and exact numerical
   receipt, through the shared strict code gate. Hold non-identifiable
   parameters or unverifiable species assumptions; no new solver or general
   modelling framework.

3. Order / tasks: C: .04

   Input and action: Only after applicable T01/T07/device and institutional
   requirements pass, execute the frozen prediction against independently
   held-out functional observations. Execute N2 afterwards.

   Output / acceptance: Local `data/gold/t06-toxin/`
   prediction/residual/uncertainty outputs and `n2.md` with proceed / narrow /
   hold / stop. Numerical accuracy alone cannot support susceptibility, therapy
   or biological validation.

The future T06 owner resolves public quantitative/model evidence; the applicable
institutional and trusted-device operators own their decisions/runs. This branch
never blocks the initial Kabuki study. No new wet-lab work is authorised by a
feasibility plan.

## Receiving record

### 28 November public-source feasibility assessment

[Batch A feasibility](feasibility.md) now records the original
GSE261305/PXD003403
methods, metadata inventories, source hashes and existing complement-model
comparison. The [safe source
receipt](../../../research/qualification/model-input-readiness-2026-11-28.json)
keeps metadata retrieval separate from molecular payloads and model execution.
The bounded assessment is [received and
archived](../../archive/model_input_readiness_20261128/index.md)
after independent content/artifact review, exact-current-base
native-hook/strict,
privacy, dependency/provider checks and passing receiving-main verification.

GSE261305's 108 assays are not an established genetically confirmed cohort.
PXD003403 is the bottom-up deposit; MSV000079351 identifies related PXD004160.
CVF identification and relative proteomic methods do not supply active exposure
or kinetics. Keep .01/.02's scientific qualification and .03/.04 open: the
inspected pair does not support an identifiable genotype-by-venom prediction.
No N1 freeze, solver selection, model inference or parent-track completion.

### 28 November conditional model reuse

Receive the [T05-owned model assessment and evaluation
contract](../../../research/model-selection-2026-11-28.md)
only when T06.01/.02 identifies eligible human inputs and a testable exposure
question. AlphaMissense or a splice predictor may supply consequence-specific
annotations; AG2 or one Borzoi-family model may supply regulatory predictions.
None supplies toxin binding, reaction rates, dose-response parameters or the
direction of genotype-dependent clinical susceptibility.

Measured single-cell response work would have a separate consumer: scVI for
observed-count integration; State for a supported perturbation/context transfer;
PIE as an unqualified newer candidate for unseen perturbations. State's
published
training-exposure limits do not support arbitrary new venom predictions. Require
actual independent functional observations, frozen conventional baselines and
calibrated response metrics before interpreting any transfer. Preserve the
feasibility hold where inputs or identifiability are missing; do not create an
animal-genomics programme or delay V01 source reconciliation. No model was run
and no new model dependency or T06 scientific milestone was completed.

### 2 December CellGemma and source-gap plan

Use the [dated CellGemma/T06
plan](../../../research/cellgemma-t06-plan-2026-12-02.md)
for the next bounded .01/.02 source decision. PXD041548 is a candidate for a
narrower observed human host-injury question; existing VenomSeq and skin RNA
studies are separate expression leads. Verify their actual records, independent
units, file crosswalks and source-specific use before selecting a scientific
consumer. No source examined here establishes the missing joint genotype,
exposure and response reference; the original mechanistic question additionally
needs active exposure, functional consequences, kinetics and independent
evidence.

CellGemma is conditional on eligible human expression inputs and a supported
task. Freeze conventional baselines and a BF16 reference before any justified
adaptation or quantised comparison. At most one task-matched alternative follows
the same reference. Reuse existing source/IO/method owners and official-device
requirements; standard hosted CI uses small software fixtures. The planning
increment adds no runtime, workflow, scientific execution or completed
milestone.
Keep the original hold until evidence changes it, or record a distinct narrower
N0/N1 question without relabelling it as genotype-by-venom validation.

The CellGemma planning increment is [received and
archived](../../archive/cellgemma_plan_20261202/index.md)
after PR #78 and its exact receiving-main verification. The
[three-source metadata
continuation](feasibility.md#2-december-continuation--three-priority-source-manifests)
and [aggregate
receipt](../../../research/qualification/t06-source-readiness-2026-12-02.json)
complete the bounded source-decision batch: PXD041548 has an explicit CC0
declaration and a 61-file inventory; VenomSeq has 192 matched assay/run metadata
records with retained paper/deposit discrepancies; the skin deposit has 25 runs
without donor allocation. Keep the parent scientific tasks and model runtime
held for the exact source/consumer requirements in that source record.

The metadata increment is now [received and
archived](../../archive/t06_source_readiness_20261202/index.md)
after PR #79 and exact receiving-main checks. The owner subsequently authorised
bounded processed-input inspection. The
[input
receipt](../../../research/qualification/t06-input-readiness-2026-12-02.json)
and [N0 decision](n0.md) record actual count/supplement acquisition,
independently
verified structure and a **narrow / benchmark-only** disposition. VenomSeq's
conventional within-deposit reproducibility question is provisionally selected;
CellGemma prediction, adaptation and quantisation are **skipped for these
inputs**
because the inspected task/decoder contract does not qualify them. No
alternative
foundation model is selected. PXD041548 supports a limited published-result
audit;
the skin donor crosswalk and original T06 genotype/mechanistic gap persist.

Next prepare the conventional N1 protocol: recorded control/plate/time and
repeat
handling, features/QC, qualified method and simplest baseline,
agreement/uncertainty
rules and applicable execution requirements. Other studies' crosswalks, raw-read
recovery and a CellGemma BF16 reference are not prerequisites. No N1 freeze or
outcome analysis occurred; this input/N0 batch has its own receiving checks.

- Scientific execution owner: **unassigned**; bounded source assessment: current
  integrator
- Quantitative branch / pinned head: **none**; source-assessment head bound in
  its PR/archive
- Data rights and checksum receipts: affirmative source-policy evidence and
  bounded processed-object hashes/structural checks recorded in
  [feasibility](feasibility.md); actual selected SEARCH SHA-1 matches its
  provider entry. Unacquired raw collections, clinical linkage and
  analysis-specific admission remain **unqualified**.
- Biological/numerical baselines: **not run**; metadata/code integration
  receipts belong in the PR/archive
- Publication / institutional gate: **unqualified**; source-specific conditions
  described in feasibility
- Conductor disposition: the 28 November source assessment and PRs #78/#79 are
  **received and archived**. This processed-input/N0 increment has separate
  receiving checks; its decision is **narrow / benchmark-only**, with original
  quantitative T06 and scientific execution **held**.

Before marking complete, link exact evidence and obtain the integrator's
receiving acknowledgement. Never infer completion from a document or synthetic
fixture alone.

### 2 December — N1 preparation and descriptive consumer

The processed-input/N0 increment is [accepted and
archived](../../archive/t06_input_n0_20261202/index.md)
after PR #80. The owner's continuation authorises this bounded next preparation.
The [prospective N1](n1.md) resolves the design and computational choices, with
fresh metadata and [method/literature
review](../../../research/literature/2026-12-02-t06-n1-review.json).
It remains **NOT FROZEN** until the run-specific owner, applicable institutional
disposition, official-device evidence and immediate pre-analysis search/freeze
are recorded. Original T06.01–.04 remain open.

Fresh source replay confirms six plate/time blocks, each with 25 venom, four
Water and three Untreated assays. The primary baseline is Water from the same
plate/time; untreated wells provide one fixed sensitivity. The implementation
uses base-R descriptive log2(CPM+1) differences and rank/direction/magnitude
agreement, with a fixed count-only feature filter. No DE significance, model
runtime, normalization search or biological independence claim is introduced.

The [preparation
receipt](../../../research/qualification/t06-n1-preparation-2026-12-02.json)
records actual fresh metadata, synthetic Python/R checks, failed local setup
gates and independent review. The receiving PR owns the exact hosted hook,
strict/privacy/provider and synthetic-container evidence. The small hosted R
job uses only invented data; the existing trusted manual local workflow has
an opt-in T06 native-R check. Neither workflow registration nor owner-device
execution is claimed. Other stream owners and dependency milestones are
unchanged.

1. Next batch: Preparation receiving

   Entry / work: Completed:
   [PR #81](https://github.com/edithatogo/rare-venomics/pull/81),
   exact receiving-main strict and synthetic evidence.

   Exit: [Accepted preparation
   archive](../../archive/t06_n1_preparation_20261202/index.md); preserve
   scientific parent.

2. Next batch: Run-specific N1 freeze

   Entry / work: Accountable operator, applicable source/institutional
   disposition, actual official-device T06 synthetic receipt, pinned original
   counts/design and refreshed targeted review.

   Exit: Immutable dated protocol/run identity, with the defined
   feature/QC/control/metric rules; no outcome-driven revision.

3. Next batch: Descriptive execution / N2

   Entry / work: Execute only the fixed admitted benchmark, retain complete
   primary/sensitivity rows and local diagnostics.

   Exit: Honest reproducibility findings, unknown/negative outcomes and N2
   benchmark/combine/stop decision. No clinical or genotype-mechanism milestone
   closure.

### 2 December — remaining admission handoff (Ponytail)

Preparation is received, not a scientific freeze. A read-only check of the
repository's manual-dispatch run listing returned zero runs; the runner
inventory endpoint was unavailable through the connected interface.
Registration, availability and actual device qualification are therefore
unverified. No dispatch or registration was attempted. Reuse the existing
main-only [official local qualification
workflow](../../../.github/workflows/local-qualification.yml) for the
invented-data check on an already registered trusted device; retain the observed
receipt. No new workflow or hosted substitute.

**Draft institutional classification request — not submitted.** Proposed scope:
secondary methodological review of already-public, established cell-line assay
records; no recruitment, intervention, new specimens, individual-level clinical
records, reidentification, clinical deployment or new linkage. Use the existing
source provenance record and prospective protocol. Keep local source material
and diagnostic outputs outside Git and Hub; separately review any proposed
release. NCBI's [GEO
disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html) provides
affirmative repository-level reuse support without waiving submitter rights. The
[NHMRC National
Statement](https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research)
2025 is operative from 23 June 2026. If Flinders is the responsible institution,
its [ResearchNow
guidance](https://staff.flinders.edu.au/research/integrity/human-ethics/apply)
includes an HREC Exempt Form; obtain the applicable institutional classification
(outside scope, exemption, or required review), not an assumed exemption.
Confirm responsible institution, investigator/operator, storage and retention
arrangements, decision reference and conditions. No institutional determination,
approval or external communication is claimed.

Defer the immediate pre-analysis literature refresh and immutable freeze until
actual device and institutional dispositions are available. No data analysis,
model execution, source download, publication, or alteration of the existing
protocol or acceptance gates in this handoff.

### 4 December — model portfolio reconciliation

The [dated portfolio contract](../../../research/model-portfolio-2026-12-04.md)
preserves the existing CellGemma skip for the inspected inputs and the
conventional descriptive N1 preparation. AlphaGenome is retained for
human rare-disease regulatory interpretation under T05, not as a substitute
for measured exposure or host-response evidence. AlphaFold 3 is limited to
a separate benign human disease structural-context candidate under T05.
No new toxin or toxin-interaction structural modelling, sequence-function
workflow or model dependency is added to T06. Existing N1 preparation,
institutional/device gates and scientific holds remain unchanged.

## 6 December — upstream pharmacogenomics and clinical toxicogenomics (issue [#117](https://github.com/edithatogo/rare-venomics/issues/117))

Owner direction: extend rather than fork; Ponytail full. Treat established
adverse-drug-response interpretation as a bounded reference for clinical
susceptibility research, not as a validated predictor of envenomation. This
independent T06 planning increment does not change the existing VenomSeq N1,
original mechanistic hold, V01/V02 ownership, or Kabuki critical path.

### Selected approach and source decisions

Owner follow-up: include all proposed resources and the wider PharmGKB/ClinPGx
ecosystem at the **planning** stage; do not implement any of them yet. The [full
cross-condition resource assessment](reference-resources.md) records what each
provides, planned incorporation, research questions, dependencies/overlap,
limitations and future source dispositions. No candidate is excluded merely
because a narrower benchmark can proceed without it. Unavailable or unsuitable
sources remain documented; they do not block qualified unrelated consumers.

Candidate [PharmCAT
v3.4.0](https://github.com/PharmGKB/PharmCAT/releases/tag/v3.4.0) (2026-07-14;
MPL-2.0): release metadata reports JAR SHA-256
`9317ef632bf6c9786ff0d9d455d4c9f6d2882ebd66ad7256b4ae958ddf454741`. Verify bytes
and runtime only in a separately authorised implementation batch. Extend
upstream using documented external allele definitions and outside-call inputs;
preserve provenance and uncertainty. No fork, port, deployment or generic
framework. ClinPGx is the foundational evidence resource; PharmCAT is the
computational reference, not a substitute for ClinPGx annotations.

This planning review is not a systematic census, source qualification, actual
acquisition or selected backend acceptance. No venom-specific clinically
validated human susceptibility interpreter was identified in this bounded
review; absence is not established.

### Execution and acceptance

1. Milestone: `T06.pgx_reference`

   Entry / smallest implementation: Pin the upstream JAR/runtime and exact
   GRCh38 positions/definition release. Use existing strict verification and
   isolated free standard hosted runner for invented fixtures if eligible. Reuse
   upstream CLI/JSON/TSV, add only a small receiving check if needed.

   Acceptance / hold: Exact hashes, commands, release-specific fixture outputs
   and independent expected calls. Cover phased/unphased, missing versus
   explicitly reference, ambiguous diplotypes/no-call, upstream outside-call
   precedence and externally typed HLA/CYP2D6 limitations. No implicit
   missing-as-reference or clinical claims; skip if no distinct consumer.

2. Milestone: `T06.toxicology_sources`

   Entry / smallest implementation: In a later separately authorised batch, use
   T08 conventions to assess every row of the [resource
   inventory](reference-resources.md), including ClinPGx ecosystem and all
   clinical/taxonomic reference sources. Reuse existing source owners and check
   overlap before any adapter.

   Acceptance / hold: Named version, stable IDs, retrieval/rights receipts,
   mapping coverage and direct/inferred distinction; assess source-specific
   redistribution and institution separately. Record a disposition for every
   source, including hold/unavailable/overlap/no consumer. A held source does
   not block an unrelated qualified benchmark. Hold restricted or unverified
   inputs; no human data mirroring, toxin sequence/target data integration or
   design.

3. Milestone: `T06.pgx_benchmark`

   Entry / smallest implementation: Only after the preceding gates are satisfied
   for the selected evidence subset (including documented dispositions for other
   candidates): N0/N1 for a small independent established human drug-safety
   annotation benchmark (e.g. DPYD/fluoropyrimidine, TPMT/NUDT15/thiopurine).
   Compare reference calls and evidence attribution; use ordinary genotype and
   adverse-event context.

   Acceptance / hold: Prespecified agreement, ambiguity/abstention, missingness,
   error and provenance; N2 review. Use synthetic/public rights-cleared
   non-identifying data only on hosted jobs. A technical replay is not a
   patient-outcome validation.

4. Milestone: `T06.clinical_susceptibility_feasibility`

   Entry / smallest implementation: Only after the benchmark: assess
   rights-cleared published study metadata for rare adverse reactions (e.g.
   metamizole agranulocytosis, chloramphenicol aplastic anaemia) and separately
   whether V01 clinical observations and V02 taxonomic reference evidence
   support a linked host question.

   Acceptance / hold: Distinguish genetic association, functional effect,
   expression response, exposure and clinical outcome; require linked
   independently admissible genotype/exposure/outcome data, ascertainment,
   confounding, independent replication, N0/N1, method and institutional gates
   before any inference. If absent, record hold, not a model. No clinical risk
   score or therapeutic recommendation.

Use the existing file-level scientific contract (original source IDs, reference
build, call/allele and uncertainty, exposure identifier, observed outcome,
evidence class and source/version, eligibility/disposition). Add only fields
required by the first real consumer; no new database, knowledge graph, shared
library, workflow or deployment in this planning increment. No modelling toxin
activity, binding, sequence-function, or optimisation. Existing release/rights
controls and current hosted-first route policy apply; approved local fallback
only for a documented workload need. Revisit dependency selection and clinical
publication fit at N0–N3. Issue #117 tracks the bounded programme; no parent
milestone is completed by this plan.

### 6 December — implementation and archival continuation

The owner authorises eligible implementation and prefers Hugging Face
preservation of missing, suitable snapshots. The [executed source and account
receipt](../../../research/qualification/t06-hf-reuse-2026-12-06.md) identifies
reusable pinned holdings and records exact CPIC v1.61.0 changelog and licence
byte checks, full database transfer failure, and proposed immutable mirror
paths. First finish current planning PR receipt/CI; then qualify exact source
and publish only reviewed allowed objects using the existing official client and
T09 release contract. No new repository or workflow solely for this purpose. The
existing raw fetcher accepts GEO only: do not bypass its allowlist. Keep T06
source milestone open until every candidate disposition is documented; do not
block independent eligible PGx work on excluded or unavailable resources. Source
qualification, software replay, transfer and scientific admission remain
different gates.

### 6 December — native data-first interpretation

Owner direction: use native reference lookups for known calls, primary versioned
ClinPGx/CPIC/PharmVar data when qualified, and upstream PharmCAT as an isolated
comparator only for a demonstrated need. The [native source and receiving
candidate](../../../research/qualification/t06-native-pgx-reference-2026-12-06.md)
uses the existing catalogue package for one bounded CYP3A5 reference-table
lookup, no new dependency or fork. Preserve source identity, uncertainty and
fail-closed behavior; do not generate clinical guidance or infer unknown calls.
Direct CPIC source transfer, selected-data redistribution and exact candidate
verification/receiving remain open. Do not reroute VenomSeq or original T06
scientific prerequisites. No scientific milestone closure.

### 6 December — receiving main and transfer attempt

PRs #119 and #120 received; #120 main strict verification and independent source
receipt passed. The [observed transfer
receipt](../../../research/qualification/t06-cpic-transfer-attempt-2026-12-06.md)
records a parent-guarded CPIC two-file upload denied by the connected token;
canonical atlas and registry unchanged. Keep the exact archival release ready;
require a write-authorised credential, fresh parent/collision checks and
immutable read-back before claiming publication. Reuse the existing CPIC source
workflow for a bounded actual-source native lookup replay and separate live
primary CYP3A5 view probe, preserving aggregate receipts and explicit
access/schema holds. No new runtime, Java deployment, payload publication or
scientific milestone completion; no change to existing scientific prerequisites.

### 6 December — actual reference receiving and primary reconciliation

PR #121 merged as `0d3c0b42c790af3be101c8eff885644a28cc2575`: [observed receipt
and next bounded
comparator](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Actual native CYP3A5 replay passed 42 lookup invocations plus two unknown
checks; primary API returned 21 unique keys but version and completeness remain
held. Compare exact primary and bundled labels and unordered reference keys only
after validating the primary Content-Range, retain discrepancies rather than
infer equivalence. Source/reference milestones in progress; clinical benchmark
and linked-data scientific inference remain conditional. No new runtime or
source publication; Hub write access still held.

### 6 December — primary key schema reconciliation

Initial #122 comparison observed complete primary CYP3A5 query (21 rows;
Content-Range `0-20/21`) but held on key mismatch. See the [actual hold and
repair
receipt](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Pinned CPIC importer documents gene-nested counts; PharmCAT uses flat counts.
Fix only source-specific key validation; fourteen local invented-input checks
passed, fresh actual-source and strict verification pending. Do not claim
agreement, versioned acquisition, clinical acceptance or publication until
applicable gates pass. No changes to milestones or edges beyond the proposed
active-status reconciliation in #122.

### 6 December — exact primary agreement and dated workbook acquisition

\#122 merged; [actual-source receipt and dated workbook
qualification](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records 21/21 shared primary/bundled keys and labels, complete query and no
disagreement. Use existing CPIC source workflow to discover one primary dated
CYP3A5 diplotype workbook through the provider file-status view; verify exact
selected identity and bounded container bytes before any workbook interpretation
or publication. Live API global release still unverified. Keep source/reference
milestones in progress and all clinical milestones conditional; no new
runtime/dependency or dataset publication. Hub token write hold unchanged.

### 6 December — dated workbook receiving and semantic replay

\#123 received and main checks passed; [dated workbook acquisition receipt and
semantic
candidate](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
record the exact 26 October 2026 source, hash and structural checks. Reuse
existing OOXML reader and key comparator to verify the literal Diplotypes rows
against the same complete primary query, using the documented gene-prefix
representation and explicit dated version. Preserve distinct workbook comparison
status and aggregate discrepancies; do not conflate source fidelity and
independent clinical validation. Both source/reference milestones remain in
progress; conditional clinical tasks and all dependency edges unchanged. Hub
transfer still held.

### 6 December — semantic agreement received; selected primary workbook panel

\#124 merged: [actual
receipt](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records exact agreement across 21 CYP3A5 keys and labels from the dated
workbook, primary API and bundled source. Reuse the existing read-only workbook
job for CYP3A5 plus TPMT, NUDT15 and DPYD, with independent dated artifact
identity/hash/structural receipts and per-source holds. Source acquisition only;
qualify each actual representation before extending native lookup, especially
non-simple call and activity-score semantics. Keep both T06 source/reference
milestones in progress and clinical tasks conditional. No data publication or
independent clinical validation; HF permission hold remains.

### 6 December — four primary sources received; literal shape qualification

\#125 merged: [actual per-gene acquisition receipt and profile
candidate](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records four dated workbooks, exact source hashes and valid containers. Reuse
the fixed matrix and existing workbook reader to profile only exact pinned
files, counting format/label presence, duplicates and score-column occupancy.
Aggregate receipt only; hold unsupported or invalid formats, do not generalise
native clinical interpretation. Parent source/reference milestones remain in
progress; all clinical tasks remain conditional, no dependency-edge change or HF
publication.

### 6 December — observed panel shape results and formatting correction

\#126 actual profiles: CYP3A5 21/21 and NUDT15 276/276 simple pairs; TPMT
1081/1225 and DPYD 0/3570. Exact source hashes verified, no duplicate simple
keys or invalid labels. [Receipt and formatting
hold](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records the sole failed strict check and formatting-only correction; fresh
verification required. Select NUDT15 for the next bounded primary reference
comparison after receiving the repaired PR. Keep mixed/unsupported
representations held and all broader scientific gates unchanged.

### 6 December — owner supersedes gene-by-gene implementation

[#126 receiving and corpus
implementation](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md):
abandon the NUDT15-only increment. Retain four-gene profiles as regressions.
Implement complete paginated CPIC catalogue enumeration and all eligible human
therapeutic reference workbook acquisition, corpus-level representation profile,
then shared known-call reference contract and automated corpus-level comparison.
Per-object rights and per-representation holds; no clinical inference, new toxin
molecular data or publication. Dependency stack: corpus acquisition root into
main, then profiler child retargeted/requalified against received main; never
deliver by merging into intermediate branch. Subsequent source families and
publication remain separately gated. Parent milestones in progress; no edges or
conditional scientific status changes.

### 6 December — actual bulk census and dependent profile

\#127 actual source run enumerated 785 catalogue entries and acquired all 15
eligible dated reference workbooks, one identity hold. [Corpus receipt and
pinned profile
contract](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Profile entire selected corpus by representation class, using exact observed pin
register and existing reader; no fixed gene list or new clinical inference.
Child depends on #127; receive into main only after serial exact-base checks.
Both parent milestones remain active, all conditional research gates retained.

### 6 December — corpus representation receipt and shared export fidelity

\#128 merged; [observed profile and next fidelity
candidate](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records all 15 pinned sources, 107328 rows (20237 simple), seven fully simple
tables. Run one corpus-wide export comparison with exact paginated primary
source receipts, simple pair key validation and literal-only non-simple
representation comparison. Preserve row-group holds and aggregate differences;
no source-only normalisation, activity-score inference, clinical admission or
new native consumer until actual evidence. No per-gene adapters or new
dependency. Integrate bounded PR against receiving main, then decide shared
reference consumer from actual source dispositions; retain scientific gates and
HF publication hold.

### 6 December — corpus fidelity received; aggregate native replay

\#129 merged: [actual receipt and shared replay
candidate](../../../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
All 15 pinned reference exports matched 107328 rows. Reuse the existing Rust
resolver for one-load aggregate replay of qualified simple rows, explicit source
identity and literal-only holds; existing single-call scope remains unchanged.
Actual replay and receiving gates required; all parent milestones and clinical
prerequisites remain open, HF publication held.

## 11 December 2026 independent existing host-response stream

[WP-VENOMICS-SOURCES-01](../../../research/qualification/venomics-source-expansion-2026-12-11/README.md)
receives 14 original processed-observation/metadata files from four further
public GEO studies. Independent response analyses use
`T06.host_response_admission` and `T06.host_response_results` ; unrelated
completion of every PGx source is not required. Retain cell, mouse, human-donor
and allergy/immunotherapy distinctions, repeated donors and batch confounding.
Existing VenomSeq, skin and urinary-proteomics sources are reused. Qualified
joint germline/exposure/outcome data remain absent; no genetic susceptibility
inference or newly frozen N1 is asserted.

## 12 December bounded scientific use

Independent ClinPGx source receiving and a fixed PGxCorpus modality benchmark
are complete at their stated scope. The full 945-document/911-PMID source was
acquired; 2,835 of 2,871 relations were scored and 36 relations in nine
documents remain
held. Cue accuracy is 65.71% versus 71.08% always-affirmed, with an
independently
verified complete disposition ledger. This is not relation detection or
independently adjudicated ADR eligibility. Broader PGx and clinical gates stay
open; T06.pgx_reference remains in_progress and T06.pgx_benchmark conditional.

[Aggregate results and limits](../../../research/qualification/scientific-use-2026-12-12/README.md)
and [source/result/review identities](../../../research/qualification/scientific-use-2026-12-12/receiving.json)
record this increment. Full source-derived outputs remain private.
WP-SCIENTIFIC-USE-06 owns repository receiving of this candidate; scientific
execution does not replace native-hook, hosted and receiving-main checks.

## 14 December 2026 — issue #117 source dispositions

[WP-T06-RIGHTS-01](../../work-packages/WP-T06-RIGHTS-01.json) reconciles the
[23 planned rows with the 18 PR #253 entries](../../../research/qualification/t06-reference-reconciliation-2026-12-14/README.md).
This accounts for each candidate, not each release or permission. Reuse the
independently received ClinPGx archive receipt; redistribution remains held.
The earlier CPIC publication holds are historical for the history/licence
files and the 15 selected workbooks only. For any selected source, retain the
version, rights, coverage and admission checks above. No change to readiness
in the [dependency graph](../../dependencies.json).

## 18 December — versioned CPIC snapshots and factorial tranches

- [x] Separate [dated CPIC archive checks][dated-cpic] from mutable provider
  measurements on code PRs. Reconcile both 15-workbook selections and the
  two separate storage objects. Check hosted archive reproduction and
  current live fidelity independently before citing either result.
- [ ] Wire `pgx_corpus_replay` and `transcriptomics_response` tranches into
  `T08.factorial_analysis_pipeline` after `T08.layered_hybrid_graphrag`
  Layers 0–2 complete, writing summary edges to Layer 3.
  See [the GraphRAG and factorial track][t08-graphrag-t06].

[dated-cpic]: ../../../research/qualification/cpic-dated-snapshots-2026-12-27/README.md
[t08-graphrag-t06]: ../t08-graphrag-factorial/index.md

## Checking public aggregate inputs

The [PGx manifest check][qualification-20261227] preserves the minimal
aggregate format. Conflicting record level, access or safety declarations
fail. A supplied safety block must be complete. A positive check grants
no source rights, clinical use or susceptibility inference.

[qualification-20261227]: ../../../research/qualification/hosted-qualification-receiving-2026-12-27/README.md
