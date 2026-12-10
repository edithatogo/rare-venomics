# Dependency-ordered tracks

Updated 10 December 2026. **Canonical first-CpG admission and N1 are
received; primary discovery is complete, and the full scientific programme
remains in progress.** Stable track IDs and dependencies are retained.
Completion is bound to the exact accepted source and protocol; later source
changes require their own qualification.

1. Execution stage: 1

   Track / milestone: T00 context and source installation

   Requires: Repository identity

   Current state: Complete for project context and pinned source; host
   auto-activation unobserved

2. Execution stage: 2a

   Track / milestone: T00 strict code qualification and native hooks

   Requires: T00 context; pinned tools

   Current state: Prior strict implementation is merged with main CI passing;
   native hooks are installed and each new candidate must pass its own full
   local/hosted gates

3. Execution stage: 2b

   Track / milestone: T01 source discovery, terms and initial transfers

   Requires: T00 context

   Current state: Initial three archive checks and 29-accession rights review
   complete; broader intake continues

4. Execution stage: 2c

   Track / milestone: T07 selected-method baseline

   Requires: T00 context; named method; strict code checks for changes

   Current state: Fork corpus, bounded native HM450/limma/enrichment, full HM450
   reference/historical fields and synthetic named/common-region consumer
   received. The canonical main `7007811e` first-CpG route is qualified;
   later PR202 source qualification remains separate

5. Execution stage: 2d

   Track / milestone: T00 hosted-first execution route / institutional route

   Requires: Eligible free hosted workload; actual approved fallback only if
   necessary / institutional process

   Current state: Current-use institutional determination is owner-confirmed on
   8 December 2026; workload-specific source, method and route receipts remain
   separate

6. Execution stage: 2e

   Track / milestone: T07 technical preprocessing acceptance

   Requires: Selected contract, required reference assets, independent technical
   fixtures and applicable device receipt

   Current state: Bounded native/reference checks, actual selected40 QC,
   independent technical adjudication and primary no-fit M receiving are
   complete at their stated scopes. Canonical first-CpG preprocessing and
   admission are received; wider platform/consumer work and later source
   qualification remain separate. Device acceptance is required only for a
   workload that selects that route. Prior failures remain preserved

7. Execution stage: 3

   Track / milestone: T01 analysis admission

   Requires: Exact cohort, controls, overlap, covariates, accepted technical
   preprocessing and applicable institutional determination

   Current state: Complete for the canonical selected40 first-CpG route;
   exact admission was independently received at 07:26:00 UTC on 10 December.
   New sources or methods repeat their applicable admission checks

8. Execution stage: 4a

   Track / milestone: T07 protocol freeze

   Requires: Data admission + selected method/independent reference contract

   Current state: Complete for protocol `86911df6`, frozen at 07:25:28 UTC
   on 10 December and independently received before the first discovery fit.
   The six-cell discovery gate still protects replication

9. Execution stage: 4b

   Track / milestone: T07 selected-method acceptance

   Requires: Frozen protocol, independent consumer-contract evidence and actual
   selected-route workload qualification

   Current state: Accepted for the exact main `7007811e` native first-CpG
   route and qualified private environment. PR202 repairs do not inherit that
   source qualification or retroactively change the old acceptance

10. Execution stage: 5

    Track / milestone: T02 Kabuki E2/E3

    Requires: T01 admission + T07 accepted route + confirmation of frozen N1

    Current state: In progress. Canonical primary discovery completed and
    was independently received. Two array-row discovery attempts failed with
    unknown partial-fit state; remaining discovery cells and replication are
    incomplete at the received cutoff. See the
    [canonical history][canonical-history]

11. Execution stage: 6

    Track / milestone: T03 focused cross-disease comparison

    Requires: T02 reference + separately admitted disease cohorts + selected
    method + N1

    Current state: Planned

12. Execution stage: 7

    Track / milestone: T04 hierarchical model

    Requires: Qualified independent disease effects/uncertainty from T03 +
    simplest baseline

    Current state: Planned, conditional on adequate data

13. Execution stage: Parallel later

    Track / milestone: T05 multimodal validation

    Requires: Admitted modalities and actual pairing; T02/T03 outputs when
    testing those modules

    Current state: Conditional; does not need T04 if no shared model is used

14. Execution stage: Separate later

    Track / milestone: T06 genotype–toxin question

    Requires: Quantitative disease/host/perturbation evidence and model
    identifiability

    Current state: Conditional, not a prerequisite for the clinical paper

See [dependencies.json](dependencies.json) for task-level prerequisites and
[setup receipt](../research/qualification/setup-receipt.md) for what was
actually performed. A partially complete parent track does not prevent work
depending only on its completed context milestone.

## Shared assurance and maturity — A01–A08

[Assurance programme](tracks/t00-assurance/index.md) (owner direction 9 December
2026) is a bounded T00 governance increment for all three streams. It does not
supersede existing scientific or publishing ownership, reopen archived T09, or
add a prerequisite to unrelated admissible scientific work. A01–A03 and A08
begin with the observed baseline and reusable qualification candidates; A04–A07
remain separately gated. See the machine-readable dependency entries and plan.

## Parallel scientific stream — Toxinology

[V01 — source reconciliation and incremental clinical
information](tracks/v01-toxinology/index.md)
([issue #30](https://github.com/edithatogo/rare-omics-atlas/issues/30)) is **in
progress for source/clinical QC; clinical analysis not executed**. The expanded
eAtlas archive and historical public-service projection have completed
[structural/version receiving](../research/qualification/v01-eatlas-event-source-2026-12-10.json).
Original October 2017 workbook bytes and separate forecasting inputs remain unresolved;
record counts do not establish independent people/events. Current-use
institutional determination is received; method qualification, clinical-unit
QC, N0/N1 and applicable workload evidence still precede inference. T06 remains
the existing cross-stream
bridge, not a duplicate. T00/T08/T09 shared capabilities apply where relevant;
no dependency on the rare-disease methylation-specific scientific gates. Keep
existing execution priority for T01/T07/T02. Machine-readable V01 entries retain
their independent source and scientific prerequisites; PR #28 is historical
received work. The [acquisition and release
record](tracks/v01-toxinology/acquisition.md) records actual retrieval and
explicit holds. V01 metadata publication is independent of clinical inference.

## Comparative Venomics

[V02: animal variation, venom evidence and clinical
linkage](tracks/v02-comparative-venomics/index.md)
is the third scientific stream authorised on 29 November 2026. Its
[source-feasibility assessment](tracks/v02-comparative-venomics/feasibility.md)
and bounded offline metadata replay are [accepted and
archived](archive/v02_source_feasibility_20261129/index.md).
The nine-source register supports narrowing source work while holding the
proposed
Irukandji comparison. Animal source admission, clinical
N1 and results remain pending. V01 owns clinical
records and outcomes; T06 owns the conditional host-susceptibility question.
Public metadata work can proceed independently of the existing clinical and
methylation gates. The initial clinical association still requires its named
V01 prerequisites, animal evidence and appropriate device acceptance. See the
[V02 plan](tracks/v02-comparative-venomics/plan.md) and `V02.*` milestones.

## Active implementation increment

- [x] [V01 publication implementation/preflight
  correction](archive/v01_publication_preflight_20261127/index.md): exact-base
  native hook, receiving-main CI, all 47 publisher tests and six-object local
  dry-run passed. Bounded correction archived; the later [Trusted Publisher
  receipt](../research/qualification/hf-trusted-publisher-2026-12-08/README.md)
  now closes actual V01 publication. Parent/source/scientific gates remain open.
- [x] [T01a — source/sample declaration
  boundary](archive/t01a_sample_contract_20261123/index.md): public 341-assay
  reconciliation and strict local CLI passed independent review and combined
  verification. Archived; its identity/independence and admission holds
  describe that historical cutoff, before the later selected40 admission.
- [x] [T07a — pinned synthetic numerical
  exchange](archive/t07a_named_exchange_20261123/index.md): actual immutable
  producer/receiver exchanges and all 34 strict gates passed. Archived for the
  bounded synthetic contract; preprocessing and scientific/device acceptance
  remain separate.
- [x] [T07b — HM450 raw/Q and annotation
  qualification](archive/t07b_preprocessing_20261123/index.md): actual
  full-universe production exports, independent mathematical/R references,
  review and all 34 combined strict gates passed. Archived for the bounded raw/Q
  contract; [PR #12](https://github.com/edithatogo/rare-omics-atlas/pull/12)
  merged with actual hook, PR and main checks passed.
- [x] [T01b — cohort-source
  curation](archive/t01b_source_curation_20261123/index.md): original-source
  roles, molecular categories, technical links, covariates and study reuse
  reconciled; its historical validator held 257 declarations and excluded
  84 by review scope. That archived ledger is not the current selected40
  admission decision; broader T01 work remains open.

- [x] [T07c — HM450 QC and detection
  receiver](archive/t07c_qc_20261123/index.md): implemented, executed,
  independently reviewed and strict 34/34 passed. Archived receiver; p-value
  exports pass and native QC parity remains held on four fields. Final
  hook/hosted evidence is recorded in its integration PR; parent
  method/device/admission gates stay open.

- [x] [T07d — native QC and curated GCT
  successor](archive/t07d_native_qc_20261123/index.md): predeclared semantics,
  one functional producer correction, real C regressions and all
  complete-universe v2 comparisons passed. Independent review and all 34 strict
  candidate gates passed; archived for this bounded technical contract. Actual
  committing-hook and hosted outcomes are recorded in the integration PR.
  Original v1 failure preserved.

- [x] [T09 — source-bound storage and
  publication](archive/t09_hf_medallion_20261122/index.md): archived after all
  16 registered inputs, original raw archives/current notices, actual scheduled
  activation and the exact canonical estate correction passed immutable
  read-back. [Receiving
  evidence](../research/qualification/t09-estate-schedule-2026-12-08.md).
  Scientific production remains with T01/T07/T02.
- [x] [T09 ready source
  preservation](archive/t09_ready_source_preservation_20261208/index.md): actual
  source acquisitions, exact supplement recovery, immutable publication,
  refreshed catalogue consumer and received engineering output accepted;
  original failures and all scientific holds retained.
- [x] [T01.09a — ontology context in the existing
  catalogue](tracks/t01-sources/plan.md): accepted source-bound MONDO reference
  dictionary and Uberon/CL metadata consumer over 2,532 memberships; 17
  mappings/eight active terms, provenance, unknowns and original literals
  preserved. Strict/hook/hosted checks and independent review passed in PR #23.
  [Exact receiving
  evidence](../research/qualification/ontology-context-2026-11-24.md); patient
  semantic qualification, scientific benefit and parent admission remain open.
  Broader resources stay assigned to existing T01/T03/T04/T05 tasks.
- [x] [T07.03e — bounded native Reactome v98
  receiver](tracks/t07-backend-qualification/plan.md): actual 2,178-pathway
  synthetic operation and independent artifact/BH review passed in PR #23. Raw
  native probability-domain failure is preserved; clinical pathway selection and
  the parent method remain open.
- Completed: [T08 API catalogue](archive/t08_catalogue_20261122/index.md),
  independently reviewed and archived before T09.
- Current scientific receiving, 10 December: the [canonical history]
  [canonical-history] receives the `2c115de6` / `b58b8eda` lineage's three
  no-fit candidates, selected40 admission, protocol `86911df6` freeze and
  independently received primary discovery under exact main `7007811e`.
  All six discovery cells must pass independent export receiving before
  replication. Two array-row discovery failures retain unknown partial-fit
  state. Row-plus-column discovery was not observed at the metadata cutoff.
  Coordinate remaining execution with its existing owner.

  The separate [primary no-fit M evidence][primary-m]
  retains `b86587b0` / `0fa72b4d`, its interrupted primary attempt and
  [array-row exit 137][failed-row].
  No row-plus-column M job ran on that lineage, and its false admission/fit
  flags remain unchanged. These are distinct from canonical discovery failures.

  The [fixed-column review][fixed-column]
  records discovery readiness 21/22, 20/22, 20/22 and replication readiness
  18/18, 17/18, 17/18; original rebuilt-level diagnostics remain historical.
  All 17 flags and the assay decisions are preserved. The 341-assay source
  ledger's 257 held / 84 scope-excluded / zero admitted describes its earlier
  cutoff, not the later selected40 scientific decision. PR202 exact-source
  qualification remains separate from the completed canonical admission.
  Broader T01/T07 work, remaining E2/E3 execution and N2 remain open.

The published metadata and source-linked Bronze are usable independently of the
optional mirror. A raw-upload transport failure does not block eligible local
technical work; it also does not close the mirror's acceptance criterion. The
[trusted hosted publication workflow](../.github/workflows/publish-hf.yml) now
supplies a source-bound route; the official-runner workflow remains an optional
fallback for a demonstrated need. [Observed publication and
blocker](../research/qualification/hf-metadata-publication-2026-11-22.md).

### 24 November receiving status

PR [#16](https://github.com/edithatogo/rare-omics-atlas/pull/16) merged at
`73f082b7b9cf6128d33f36edb9d24d4f0838cd8f`; [main strict CI
45396711579](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45396711579)
passed. Source replay: 11/11 cases, 11/11 control sex/age concordance, 22 held,
none admitted; recruitment origin and biological independence unresolved. PR
[#17](https://github.com/edithatogo/rare-omics-atlas/pull/17) and its
receiving-main checks passed. Its bounded native HM450, synthetic limma and
corrected missMethyl receiver remain accepted, with the original raw native
probability failure preserved.

PRs #20, #21 and #19 are merged; combined main
`dc2433ddb9d5778ce2a1df37b1d001068209d19a` passed [strict run
45406048312](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45406048312).
Their historical premerge evidence gaps remain recorded in the [T07
receipt][backend-receiving-history]. #21's
new technical QC run failed at annotation loading before its new outputs; the
reviewed successor uses native hg38 coordinates/masks and explicit
missingness/endpoint/control evidence. It requires an actual passing
current-code run, not acceptance by merge.
[Cleanup](../research/qualification/merged-branch-maintenance-2026-11-24.md)
actually deleted seven refs; the successor corrects squash-merge handling for
the six retained refs and includes four now-merged exact heads. Receive
current-base checks before the successor merge and observe actual
deletion/re-list afterward. The [native
contract](tracks/t07-backend-qualification/selected-contract.md) and [N1
draft](tracks/t07-backend-qualification/n1.md) now make production,
scientific-policy and freeze gaps explicit. External prerequisites, biological
independence, actual cohort QC and N1 remain open.
[Issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15).

### 25 November ontology/native receiving status

[PR #23](https://github.com/edithatogo/rare-omics-atlas/pull/23) merged as
`92639afe9b219e2814bbedf4faffa9e2b3bb882f` after exact-current-base strict/hook,
privacy, dependency, Codecov and [native run
45413616413](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45413616413)
passed, followed by independent artifact review. Actual merged tree
`8c9feacf04c3277338dea7835a6f6d70dfd76f27` equals the tested/local/API tree.
T01.09a and bounded T07.03e are received; [merged-main strict run
45417852753](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45417852753)
subsequently **passed** on that exact merge. See the [full
qualification](../research/qualification/ontology-context-2026-11-24.md) for
exact artifacts, source hashes, preserved failed attempts and the PR #22
merge-before-native-completion gap.

The native run records historical legacy-route execution and a
fixed-denominator/exclusion audit; its 89.5693% valid fraction does not meet the
prospective 95% criterion. Later review found all 848 exported control `Type`
values malformed and numeric. Pinned-source diagnosis implicates the legacy
control attribute; intended pOOBAH/noob negative-control backgrounds remain
unqualified pending the corrected-route replay proposed in
[PR #24](https://github.com/edithatogo/rare-omics-atlas/pull/24). The historical
artifacts do not separately export a `negControls(raw3)` row count. The
independent ontology and unchanged limma/Reactome synthetic scope retain their
acceptance. Clinical thresholds/control ranges, biological independence,
production cohort QC, institutional/device acceptance and N1 remain open.

### 25 November — PR #24 prior-base control correction

Prior-base PR #24 native run 45418562201 and strict/hook run 45418562021 passed
for the exact candidate tested against 92639afe9b219e2814bbedf4faffa9e2b3bb882f.
The later PR #25 receipt-only merge at bcccd781fea89895c0ca1e4af1ea43f8d45e1073
passed main strict run 45424094141. This candidate retains those receipt changes
and the unchanged tested R blob. Fresh exact-current-base native, strict/hook,
privacy, dependency, coverage and review are still required before integration;
the prior pass is not a current-base pass.

The prior-base native correction reproduced zero legacy negative controls and
restored 614 finite negative-control pairs from 850 manifest controls (848
available pairs, two explicitly unavailable). The fixed hg38 denominator remains
408,966; 366,397 valid (89.59106625%), versus 366,308 legacy, 89 gained and zero
lost. Disjoint exclusions: 292 bead/address and 42,277 subsequent detection
failures. Across all 486,427 probes, 436,288 detection p-values, 94 masks and
376,178 beta values changed; maximum p-value and beta differences
0.00288613970205076 and 0.00284753124099446; independent ECDF error zero and
direct/staged native noob comparison passed. The same fixture still fails the
prospective 95% rule. The technical exercise is not clinical cohort QC. [Native
receipt](../research/qualification/t07-native-reference-candidate.md). [N1
v0.2](tracks/t07-backend-qualification/n1.md) records prospective research rules
without freeze, admission, institution or owner-device acceptance. The
independent ontology and synthetic enrichment increments remain accepted within
their existing scope.

### 25 November — current-base PR #24 received; next synthetic boundary

PR #24 merged at `2887190af4e36344035976874a3a861b18a844a0`, exact tree
`075eb254c5497a1982a62cb630db32394e983bdb`, after strict/hook 45439556375,
privacy, dependency, Codecov, native 45439555949, independent artifact replay
and completed exact-head code review. [Receiving-main strict
45470728322](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45470728322)
passed 24 November 19:37:25 UTC. Strict artifact 14956688047, published SHA-256
`8b63325975e248966265f03c6964958b5a2d4b5d8a3454b2284e685e429ac802`; log confirms
exact revision and strict success, locked inventory, coverage publication and
privacy. PR-only dependency/hook steps correctly skipped on push. Full
independent premerge artifacts and review are linked in
[issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7140536830)
and [merge
receipt](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7142176195).
Bounded canonical negative-control route accepted on the unrelated fixture: 614
finite negative pairs restored; 366,397/408,966 valid, 89 gained/0 lost,
independent ECDF exact, direct/staged noob agreement; prospective 95% criterion
still rejects the fixture. No scientific cohort, clinical threshold,
institution, device or N1 acceptance.

Next bounded synthetic N1 v0.2 receiver (T07.03g, pending native execution and
review): extend only the existing limma stage. Use 19 synthetic features and 12
synthetic samples, rank-six case/age/sex/chip design. Independent NumPy replay
confirms 13 complete-case primary features, 15 sensitivity features (at least
80% valid per arm, full rank, at least five residual df), 3 disjoint zero-based
half-open 1 kb regional scores from exact complete-case member CpGs and 2
undersized bins excluded. Explicitly test inadequate coverage, low df, rank loss
and nonautosomal exclusion. Expected regional effects and ordinary SE are pinned
from independent arithmetic in
[preflight](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7142234743).
Each complete family uses native limma unweighted lmFit and eBayes,
nontrend/nonrobust, separately; compare exact identities, OLS, native/reference
ordinary SE, residual df, posterior variance, moderated SE, intervals,
probabilities and full-family BH. Export the design, missingness and exclusion
audit, exact region membership and score matrices and all fit rows for
independent replay. No change to prior native preprocessing/enrichment or sample
acceptance. Pending actual current-base hook,
strict/privacy/dependency/provider, native artifact replay and review. This is
synthetic only; production ingestion, replication-region common-probe rules,
cohort-scale qualification and N1 freeze remain held.

## Executing one ready batch

1. Read the selected specification and plan; claim only its named paths. Record
   the starting commit and unresolved prerequisites. The tables below refine
   existing tasks; they do not add parallel copies of the same milestone.
2. Install the native hook using [the CI
   contract](../research/ci-plan.md#install-the-native-pre-commit-hook), then
   run
   `uv run --project tools/hf-release --frozen --python 3.15.2 python
   scripts/verify.py --deep`
   and retain the baseline receipt. Run the same strict command after the
   change. The default includes debug/release tests, docs, lint, dependency
   audit, coverage and the pinned numerical receiving gate; `--deep`
   additionally scans reachable Git history and requires a complete clone.
   Missing tools, skipped required checks and failed checks are unresolved
   gates, never passes.
3. Use each plan's inputs, outputs and pass/fail criteria. A future output path
   below is an acceptance target, not a claim that the file or command already
   exists. For an unselected scientific backend, first freeze its real command
   in T07.02; do not fabricate a runnable analysis CLI in a plan.
4. Keep participant-level manifests and scientific results in ignored
   `data/silver/` or `data/gold/`. Commit only cleared metadata, synthetic
   fixtures, code, aggregate decisions and receipts. Record the exact data
   hashes separately from Git source identity.
5. Review the smallest completed increment, record actual commands/outcomes,
   then start its dependent. Code checks, hosted PR checks, official
   owner-device acceptance, source publication and scientific admission require
   distinct evidence. Mark a parent complete only when all of its original exit
   criteria pass.

### Readiness and blocking owners

1. Next task: T00 strict command and hosted PR workflow

   Can proceed on current evidence?: Accepted code increments have exact
   hosted/native-hook receipts; all four protected main checks are active

   Owner and resolution of the remaining dependency: Current CI integrator
   preserves failed attempts and exact source/provider receipts; required merge
   settings are verified, with no bypass or new administrator permission needed
   for these changes

2. Next task: T01 public source reconciliation / synthetic cohort contract

   Can proceed on current evidence?: Initial 341-assay reconciliation and
   structural contract archived; remaining participant/admission evidence open

   Owner and resolution of the remaining dependency: T01 implementation owner;
   source evidence resolves identity, unknowns remain excluded from inference

3. Next task: T01.09a public catalogue ontology context

   Can proceed on current evidence?: Complete for the accepted bounded metadata
   consumer; PR #23 merged

   Owner and resolution of the remaining dependency: T01 retains
   patient/selected-reference qualification; T03/T04/T05 separately test
   scientific benefit. Unneeded resources do not block admission

4. Next task: T07 selected preprocessing/QC method

   Can proceed on current evidence?: Named synthetic/raw-Q and explicit native
   QC v2 technical boundaries pass; original v1 failure preserved

   Owner and resolution of the remaining dependency: T07 owner qualifies
   selected native R/Bioconductor preprocessing and scientific rules, then
   records exact-workload evidence on the eligible hosted route or justified
   fallback; alternate C/Rust precision work only for a demonstrated consumer
   need

5. Next task: T01 analysis admission / T07 protocol freeze

   Can proceed on current evidence?: Current-use institutional determination
   received; exact source/cohort/QC admission and N1 remain open

   Owner and resolution of the remaining dependency: T01 resolves source and
   biological-unit evidence; T07 qualifies the selected cohort/method and
   freezes N1

6. Next task: T09 original raw mirror / canonical estate

   Can proceed on current evidence?: Original T09 mirror, canonical estate
   correction and actual scheduled activation are complete at their archived
   scopes. [PR #200 receiving](../research/qualification/pr200-main-publication-independent-receiving-2026-12-10.json)
   verifies 29 registered releases, 204 declared objects and 232 inventory
   records, including completed AIHW publication; these are not 29 fully acquired
   accession datasets or scientifically admitted inputs

   Owner and resolution of the remaining dependency: Preserve completed T09
   scopes and receive subsequent source-specific increments separately. No
   blanket credential/device permission remains missing for this registered
   publication route; scientific admission remains with its existing owners

7. Next task: T02, then a justified T03 or T05

   Can proceed on current evidence?: Blocked until their named data, method,
   qualified-workload and N1 receipts pass

   Owner and resolution of the remaining dependency: Receiving scientific track
   owner; do not substitute a code test or metadata publication

8. Next task: T04 / T06 / optional ports

   Can proceed on current evidence?: Conditional, outside the initial clinical
   critical path

   Owner and resolution of the remaining dependency: Selected track owner;
   activate only for the adequate data or concrete capability need in its
   specification

## Linked plans

- [T00 governance and operating prerequisites](tracks/t00-governance/index.md)
- [T01 sources, rights and cohort admission](tracks/t01-sources/index.md)
- [T07 selected backend
  qualification](tracks/t07-backend-qualification/index.md)
- [T02 Kabuki replication](tracks/t02-kabuki/index.md)
- [T03 cross-disease comparison](tracks/t03-comparison/index.md)
- [T04 hierarchical inference](tracks/t04-hierarchical/index.md)
- [T05 multi-omics](tracks/t05-multiomics/index.md)
- [T06 toxin feasibility](tracks/t06-toxin/index.md)
- [V01 clinical toxinology](tracks/v01-toxinology/index.md)
- [V02 comparative venomics](tracks/v02-comparative-venomics/index.md)

## Fork dependency and fallback

The [MassDynamics-derived
fork](https://github.com/edithatogo/limma-rust/blob/main/conductor/tracks.md)
follows LM00 → LM01 → LM02 → LM03 for Rust methylation admission. Conditional
LM04 dependency substitutions and LM05 method additions are selected only for a
demonstrated need. A required extension can be scheduled before an LM03 retry;
LM03 success is not its prerequisite.

The atlas can select a qualified R/Bioconductor reference route while Rust
admission continues. That route still needs method, data and actual
workload-specific execution evidence on an eligible hosted or approved fallback
runner; a named fallback is not automatically accepted. Neither a full
SeSAMe-rust port nor every candidate library is on the initial critical path.

## Reprioritisation

Every analysis requires N0/N1 before, N2 after and N3 at submission. The
scheduled weekly literature watch supplements those gates. Reorder at explicit
decision points when a dataset is unusable, a new paper changes novelty or a
simpler dependency removes work. Preserve frozen analyses and historical
results.

Tracks are work packages, not paper allocations. The default clinical bundle is
E0 + E2 + E3, with E1 and backend checks in support. E4–E6 extend that paper or
form one later coherent study only when the evidence warrants it.

### 29 November 2026 — current bounded T07 and T01 source receiving

- [x] [T07 — full reference and synthetic named/common-region
  consumer](archive/t07_native_reference_consumer_20261129/index.md): PR #55 at
  `1a91b6568cdc63edfc27141c61b5e72d21571413`, actual native/strict/hook/provider
  checks, independent source/output review and receiving-main strict 46244370507
  plus native 46244370477 received. Close T07.03h only; parent method,
  scientific and device milestones remain open.

This current receipt supersedes the older dated T07.03g/03h pending execution
notes at their bounded scope. PR #27 receiving-main 45491124254 is passed;
its recorded after-merge automated-review ordering remains historical.
The [canonical source-age
handoff](../research/qualification/t01-discovery-age-reconciliation-2026-11-29.json)
is received under PR #57 at `2ffa560104397a722e4ca9f5b4e657b64583fae1`; it
locates the original
case blood-collection-age field while preserving unresolved value/version and
control-timing interpretation. It selects no age version or cohort for
inference.
The [N1 draft](tracks/t07-backend-qualification/n1.md) and all T01 admission,
T01.09b full platform/gene/transcript, T07 parent, institutional,
official-device
and E2/E3 gates remain open. V01, V02 and T06 ownership/dependencies are
unchanged.

### 4 December — sequential foundation-model comparisons (conditional)

The [dated portfolio and benchmark
contract](../research/model-portfolio-2026-12-04.md)
reconciles MedGemma 1 → 1.5 → 2 and subsequent TxGemma evidence evaluation
with V01.03/.06, and explicitly represents the existing T05 AlphaGenome
comparison and conditional benign human-protein structural interpretation.
See the appended milestones in [dependencies.json](dependencies.json).
Existing milestones, source holds, T02 priority and T06 N1 preparation are
unchanged. Optional model comparisons do not gate the structured-only clinical
route. No model weights, benchmark outputs, new runtime or clinical acceptance
have been received.

### 4 December — receiving model evaluation and CI discipline

- [x] [V01 bounded model-evaluation
  preparation](archive/v01_model_eval_20261204/index.md):
  \#90 received on main `9048aa3e18d2bd662e609c3f8cb589f78955919b`
  with exact tested tree, native-hook receipt, full strict and receiving-main
  verification, 169 harness tests and 100% changed-code coverage.
  V01.03a/b and offline V01.03c only; V01.model_reference and all
  scientific/device gates remain held.
- [~] T00.10: #91's full-scope implementation and receiving main passed.
  [Planning-only
  canary](../research/ci-plan.md#4-december--accepted-full-scope-implementation-and-first-planning-only-canary)
  is pending actual hosted execution and timing. Keep full verification
  for code and unknown changes. No new scientific milestone closed.

### 5 December — hosted-first execution routing

The owner directs use of free standard public GitHub-hosted runners
wherever feasible. The [execution policy](../research/local-development.md)
and [dependency graph](dependencies.json) supersede historical blanket
local-runner prerequisites. Six direct dependency edges now point to
the existing hosted CI infrastructure milestone, retaining the actual
workload-specific route/qualification gate. No scientific milestone
status, data admission, N1 freeze, or original numerical requirement
has changed. Restricted clinical or human-level data remain excluded
from public hosted processing. T09.raw_mirror retains its specific
local-only transport hold. T06 remains deferred. Do not reinterpret
earlier technical receipts as actual model or scientific results.

The specific raw-mirror transport hold in this historical 5 December record is
superseded by the [8 December executed
publication](../research/qualification/acquisition-admission-2026-12-08/README.md).
The three original archives are mirrored and verified. Current-use
institutional confirmation is received separately; original scientific
limitations remain.

### 5 December — selected-consumer-first Kabuki replication

The [dated route and prior-art
decision](../research/qualification/t02-replication-route-2026-12-05.md)
reconciles #98's supplementary historical census against the B2/B5 revision
counts and prioritises potential HM450-to-HM450 E2/E3 (GSE97362 and GSE116300).
Source, biological independence, approved processing, institutional, QC and N1
gates remain open. GSE218186 EPIC reference/mask qualification is conditional on
its actual consumer, not a universal prerequisite. Reuse established
SeSAMe/minfi and native limma; no new harmonisation/transcript framework. The
dependency graph keeps all 50 statuses and edges, scopes acceptance to the
selected experiment and repeats gates for later arms. Optional model and T06
work does not block this priority. No disease effects computed.

### T06 — conditional clinical toxicogenomics extension (6 December 2026)

[Issue #117 and bounded T06
plan](tracks/t06-toxin/plan.md#6-december--upstream-pharmacogenomics-and-clinical-toxicogenomics-issue-117)
add planned `T06.pgx_reference` and `T06.toxicology_sources` in parallel, then
conditional `T06.pgx_benchmark` and `T06.clinical_susceptibility_feasibility`.
Extend upstream PharmCAT through documented file inputs/outputs rather than
fork. Include every previously proposed resource and the wider ClinPGx ecosystem
in the [cross-condition resource
assessment](tracks/t06-toxin/reference-resources.md); actual integration is
deferred until separately authorised and justified by a qualified consumer. V02
owns venom reference identity, V01 clinical event/outcome records, T08 shared
source conventions. No fourth stream, new dependency yet, clinical prediction,
scientific admission or change to VenomSeq/original T06 and Kabuki priorities.
Existing gates remain. This planning candidate is not a passed implementation
receipt.

### T06 native PGx reference refinement

Issue #117: native data-first selected known-call lookup in existing catalogue;
[candidate
receipt](../research/qualification/t06-native-pgx-reference-2026-12-06.md).
PharmCAT remains an isolated optional reference, not mandatory Java
infrastructure. All milestone IDs, statuses and edges unchanged; no scientific
acceptance, new source mirror or complex caller.

### T06 — actual reference replay received

Issue #117: [actual source and receiving
receipt](../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records #121 merged, native pinned CYP3A5 table fidelity passed and primary CPIC
API access observed. `T06.pgx_reference` and `T06.toxicology_sources` are in
progress, not completed; exact primary key/label reconciliation, versioned
acquisition and Hub transfer remain open. All prerequisites and scientific
conditional statuses unchanged. No Java runtime, clinical admission, source
publication or change to original scientific priorities.

T06 #122 source comparison: initial complete primary response held on schema
mismatch; [observed hold and source-specific
correction](../research/qualification/t06-primary-pgx-replay-2026-12-06.md)
records the fourteen local regression checks. Keep both source/reference
milestones in progress pending actual replay and receiving verification;
clinical milestones remain conditional.

T06 #122 received: [actual primary agreement and dated artifact
candidate](../research/qualification/t06-primary-pgx-replay-2026-12-06.md);
21/21 keys and labels equal in complete CYP3A5 query. Native reference/source
milestones remain in progress; versioned source acquisition, wider reference
qualification and authorised Hub transfer still open. No scientific milestone
closure or dependency-edge change.

T06 #123 received: [dated primary workbook receipt and semantic
replay](../research/qualification/t06-primary-pgx-replay-2026-12-06.md). Byte
and archive structure qualified, actual literal-content comparison pending. Keep
source/reference milestones in progress and all clinical milestones conditional;
broader source acquisition and HF permission hold remain.

T06 #124 received: [actual dated workbook agreement and primary panel
candidate](../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Three-source CYP3A5 fidelity established (21/21); bounded primary artifact
qualification extended to TPMT, NUDT15 and DPYD through the existing workflow.
All 54 milestone IDs/statuses/edges retained; no scientific milestone closure or
Hub publication.

T06 #125 received: [actual four-workbook acquisition receipt and bounded
source-shape
profile](../research/qualification/t06-primary-pgx-replay-2026-12-06.md). All
four source bytes qualified; only CYP3A5 has full table fidelity. Three further
genes require observed semantic/consumer qualification. Both active milestones
remain in progress, no clinical milestone closure or Hub publication.

T06 #126 actual profiles observed: [four exact-source profile receipts and
formatting
hold](../research/qualification/t06-primary-pgx-replay-2026-12-06.md). NUDT15
has a fully simple literal shape; TPMT and DPYD remain held for non-simple
representations. Strict CI initially failed only on Python formatting; corrected
candidate awaits fresh verification. No new native support or scientific
milestone completion.

T06 #126 merged; [corpus-first owner direction and receiving
receipt](../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Supersede gene-by-gene adapters with paginated catalogue census, eligible
workbook acquisition, corpus-level representation profile and later shared
native reference contract. Stack dependent increments; integrate serially into
main with exact-base receipts. Both source/reference milestones remain in
progress, all scientific holds and dependency edges retained.

T06 corpus-first stack: #127 observed 785 catalogue records, 15 eligible
reference workbooks acquired, one identity hold; [pinned profile
candidate](../research/qualification/t06-primary-pgx-replay-2026-12-06.md).
Generalised source-shape qualification is a dependent increment, not additional
admitted native genes. Keep existing clinical holds and source rights, integrate
serially after receiving checks.

T06 #128 received: [corpus profile and shared export-fidelity
candidate](../research/qualification/t06-primary-pgx-replay-2026-12-06.md). 15
pinned workbooks profiled, 107328 source rows, seven wholly simple tables;
mixed/other representations remain unadmitted. Compare all selected therapeutic
references with one bounded exact-range source job and aggregate class-specific
dispositions. Both active milestones stay in progress, all existing clinical
dependencies preserved; no per-gene adapters or publication.

T06 #129 received: [corpus fidelity and shared native replay
candidate](../research/qualification/t06-primary-pgx-replay-2026-12-06.md). All
15 pinned exports agreed; qualify simple reference rows in bulk with
literal-only holds. No new single-call support, scientific acceptance or
dependency-edge changes.

### 7 December — bounded engineering receiving and retained scientific gates

The [receiving archive](archive/engineering_receiving_20261207/index.md)
reconciles the actual extraction, clinical routing, vocabulary/measurement,
named-artifact/Gold and research-evidence deliveries. It also records the
separate molecular/V02 and T00 integration outcomes with passing actual
receiving-main checks. Superseded PRs remain identified as such;
the archive preserves original failures and the #113 review chronology.
These are receiving increments within existing tracks, not completed
scientific parents. All 54 milestone identifiers, statuses and dependency
edges remain unchanged. T01/T07/T02 source, independence, QC, institutional,
workload and N1 requirements, and the separate V01/V02/T06 requirements,
retain their existing scope.

### 7 December — persisted acceptance before expansion

The [dated engineering
review](../research/qualification/engineering-acceptance-2026-12-07.md)
links actual V01/T07 replays, output-bound interpretations and demonstrated
publisher fixes before further source or ontology expansion. The original #113
premerge chronology remains unverified; present-day assurance is retrospective.
Final repository integration is evidenced by its exact-source PR and receiving
receipts. All 54 milestone statuses/edges and scientific parents remain
unchanged.

## 8 December — authorised dataset and experiment pipeline

The owner authorises reviewed dataset acquisition and HF publication, analysis
on verified input arrival, the intended graph and bounded factor plans, and
retained human/machine experiment outputs. The [executable
plan](../research/experiments/README.md)
reuses existing T08/T09 publication and T07 receiving responsibilities.
Conductor
remains the readiness authority. Explicit input manifests and complete cell
dispositions preserve held sources and analyses. Source publication does not
admit cohort analysis or freeze a scientific N1. The [V01 publication
receipt](../research/qualification/hf-trusted-publisher-2026-12-08/README.md)
closes its historical credential hold; the first complete automated analysis
loop is the selected synthetic T07 receiving/Gold projection. Exact pipeline
acceptance is recorded after its actual hosted execution and immutable output
read-back.

### 8 December — acquisition and admission reconciled

The [independent
reconciliation](../research/qualification/acquisition-admission-2026-12-08/README.md)
receives the actual three-archive mirror, seven registered releases, engineering
output and repeated no-op, and the already successful PR #107 MethylAid
comparator. Fresh catalogue acquisition completed 29/29 accessions and 114/114
requests; file listings are not full original-file acquisition. The 341-assay
declaration ledger still has 257 held, 84 review-scope exclusions and zero
scientifically admitted cohorts. N1 remains unfrozen. Current HF estate write
denial is distinct from the working atlas OIDC publisher; broad original-source
selection and actual scientific evidence remain with the existing owners.

### 8 December — institutional current-use confirmation

The owner confirmed that an institutional determination exists and directed
continuation with the current use. T01.institutional_classification and
V01.institutional are received for that scope. The [exact owner
confirmation](../research/qualification/acquisition-admission-2026-12-08/institutional-current-use.json)
supersedes the earlier unconfirmed institutional blocker without inventing a
decision document or reference. Scientific admission, source identity/rights, QC
and unfrozen N1 remain distinct.

[backend-receiving-history]: ../research/qualification/t07-native-reference-candidate.md#receiving-history-reconciliation

[canonical-history]: ../research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json
[primary-m]: ../research/qualification/selected40-primary-m-independent-review-v2-2026-12-10.json
[failed-row]: ../research/qualification/selected40-array-row-M-failed-attempt-2026-12-10.json
[fixed-column]: ../research/qualification/selected40-fixed-column-loo-independent-addendum-2026-12-10.json
