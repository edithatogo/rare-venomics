# T07 performance engineering and Rust migration plan

Owner direction: 19 December 2026, Australia/Brisbane.
Work package: `WP-T07-PERFORMANCE-RUST-01`.
This is an executable plan. Implementation, numerical qualification,
performance gain and sustained maturity are not completed by accepting it.

Read the [performance design][performance], [P1 migration plan][migration]
and [SeSAMe repair dossier][sesame-repair]. Reuse the existing T07 and central
F04 tracks. The [dependency graph][dependencies] remains the sole milestone
readiness record. P01-P12, SR, QC and EN labels below identify work units, not
new canonical milestones or a second acceptance ledger.

## Scope, ownership and receiving

Root integrates the consumer work package. The existing repository-standards
F04 owner receives common measurement/contracts before the consumer advances
a central implementation pin. The existing limma-rust owner retains numerical
and fitting changes. One writer owns each overlapping path; independently
scoped reviewers inspect the complete candidate and retained failures.

This planning increment owns the four new plan/design files, their discovery
links in T07 and the existing roadmaps, its work-package record and the bounded
archive reconciliation. It does not alter the shared dependency graph,
scientific protocol, backend pin, numerical tolerances or runtime code.
Future implementation reservations must be narrowed to the actual batch and
rechecked against live candidates before editing.

The active package directory already contains the configured maximum of 100
records. Archive the actually received `WP-T02-FREEZE-ATOMIC-01` record intact
and link its original acceptance and receiving evidence. Keep the DPB atomic
record in the active registry: the frozen dense-retrieval case references it.
Register this substantive successor in the freed slot. Retain all original
numerical failure and rollback evidence; do not enlarge the cap or remove
unreceived work merely to make room.

## Conductor mapping

- **Existing owner / milestone:** T00 / `T00.strict_code` **Work in this
  programme:** Harness adapter and pinned central inheritance **Scope
  retained:** Every candidate requalifies; no new acceptance from an old pass

- **Existing owner / milestone:** A05 / `A05.advanced_verification` **Work in
  this programme:** Fault injection, fuzz/property/mutation and portability
  checks **Scope retained:** Applicability and actual execution required

- **Existing owner / milestone:** A07 / `A07.operational_maturity` **Work in
  this programme:** Resource baselines, regression evidence, rollback and
  maintenance **Scope retained:** Advisory metrics do not grant deployment

- **Existing owner / milestone:** T07 / `T07.technical_preprocessing` **Work in
  this programme:** SeSAMe DPB repair and bounded QC compatibility **Scope
  retained:** Completed native scope remains complete; optional Rust scope
  remains held

- **Existing owner / milestone:** T07 / `T07.consumer_contract` **Work in this
  programme:** QC/enrichment method and consumer exports **Scope retained:** No
  widening of existing accepted method scope

- **Existing owner / milestone:** External limma LM tracks **Work in this
  programme:** Existing full-scale qualification and measured fitting
  optimisations **Scope retained:** Current producer pin and failed numerical
  evidence preserved

- **Existing owner / milestone:** Central F04 **Work in this programme:** Common
  performance evidence and validation contract **Scope retained:** Consumer
  numerical/rights rules remain consumer-owned

## Dependency order

```mermaid
flowchart TD
  A["P01 frozen inventory"] --> B["P02 central harness contract"]
  A --> C["P04 SeSAMe parity repairs"]
  B --> D["P03 measured baseline"]
  C --> E["P05 complete method receiving"]
  D --> F["P06 measured optimisation"]
  E --> F
  B --> G["P07 QC and P08 enrichment ports"]
  G --> H["P09 robustness and portability"]
  F --> H
  H --> I["P10 inheritance and P11 rollout"]
  I --> J["P12 sustained maturity"]
```

Source/licence and independent method contracts precede each new port.
SeSAMe repairs need not block central profiling, independent QC arithmetic
fixtures or enrichment planning. Unrelated admitted scientific routes retain
their current prerequisites.

## Executable work units

### P01 — Freeze the actual workload and evidence

- [ ] Recheck current main, open PRs, package reservations and existing
  upstream implementations. Identify concrete runtime callers, not just
  library imports or an old roadmap entry.
- [ ] Create source/lock/input/oracle manifests with exact identities,
  supported options, sizes, seeds, thread budgets and expected full outputs.
- [ ] Record existing timing coverage and unavailable metrics; preserve the
  original SeSAMe and limma failed families as regression inputs.
- [ ] Predeclare per-lane minutes, RAM, disk, artifact size/retention and
  stopping rules, with free standard public hosted execution only.

Exit: reviewed frozen workload and resource protocol; no benchmark claim.

### P02 — Receive the reusable central measurement contract

- [ ] Use existing F04 paired evaluation and research evidence components.
  Map actual native/Python/R outputs and add only a missing bounded adapter.
- [ ] Qualify input validation, units, process scope, parent/child identity,
  provenance and rejected stale/partial/malformed evidence.
- [ ] Keep common code in repository-standards; retain local method workloads.
  Reference its exact reviewed revision and receiving evidence before adoption.

Exit: centrally received capability or an explicit source/receiving hold.
Do not copy the shared engine into a second independent implementation.

### P03 — Profile and establish uninstrumented baselines

- [ ] Add stage spans for parse, join, Q/C/D/P/B, views, QC, fit and export.
  Profile native subprocesses directly and record collection coverage.
- [ ] Run separate diagnostic profiles and uninstrumented paired repetitions.
  Keep cold/setup/network/build and warm-compute questions distinct.
- [ ] Exercise no-change, deliberate slowdown, excess allocation, wrong-output,
  skipped-work and incomplete-run controls.
- [ ] Calibrate variance and consumer-specific budgets. Preserve every raw
  observation and distinguish repeats from independent matched runner blocks.

Exit: reproducible baseline and sensitivity/noise report; initially advisory.

### P04 — Repair SeSAMe numerical and masking semantics

- [ ] Execute SR-01/SR-02: pinned reference contract and independent stage-fed
  fixtures, including raw/Q/QC preservation and full metadata/control lineage.
- [ ] Execute SR-03: complete D mapping, tie/extrapolation, RGdistort masking,
  derived-beta floors and every QC reader of these masks.
- [ ] Execute SR-04/SR-05: shared background/control pools, P sparse semantics,
  B robust estimation and separately qualified normal-exp tail arithmetic.
- [ ] Execute SR-06: independent C address-lookup repair and new reference pin,
  preserving the original failed comparison and direct R/Rust diagnostic.

Exit: each supported component matches the independently frozen contract.
A partial dye correction, tolerance change or discarded mismatch is not done.

### P05 — Receive complete SeSAMe method parity

- [ ] Execute SR-07: all six stages, both complete retained EPIC platforms and
  separately scoped HM450 qualification, without dropping any field or probe.
- [ ] Require exact masks, missingness, IDs/channels and threshold decisions;
  apply original continuous tolerances and retain all residuals.
- [ ] Execute SR-08: independent review, current-base installed-hook and full
  hosted checks; verify actual receiving-main source and artifacts.
- [ ] Record supported options/platforms explicitly. Update only accepted
  optional Rust scope; native qualification and cohort admission stay distinct.

Exit: complete bounded method acceptance or an enumerated remaining hold.
No automatic producer/default-method switch follows.

### P06 — Optimise only measured hotspots

- [ ] Rank whole-workload costs and compare avoided copies/work, bounded
  cache/layout/batching changes and thread budgets before new dependencies.
- [ ] At the limma owner, examine factorisation reuse for identical effective
  designs only if profiling supports it; retain full-family EB/BH and rank.
- [ ] Run one coherent optimisation experiment, complete oracle comparisons,
  then uninstrumented kernel and end-to-end receiving.
- [ ] Reject ineffective complexity; record negative results. SIMD, PGO,
  allocators and parallel reductions need separate measured qualification.

Exit: useful measured improvement with uncertainty and preserved semantics,
or a documented decision to retain the simpler implementation.

### P07 — Implement P1 numerical QC

- [ ] Execute QC-01/QC-02: source/licence disposition, actual caller profile,
  pinned MethylAid method and intermediate independent reference exports.
- [ ] Execute QC-03 to QC-05: five metric calculations, complete-locus
  detection, exact equality flags and current serializer contract.
- [ ] Execute QC-06: the technical corpus and independently supported platform
  scope. Carry QC-07/QC-08 performance, shadow and maturity work into P09-P12.

Exit: the named QC implementation passes M0-M2 for its declared scope.
P09-P12 complete its later maturity gates. A pOOBAH replacement cannot stand
in for MethylAid detection.

### P08 — Implement P1 probe-aware enrichment

- [ ] Execute EN-01/EN-02: method/licence contracts and complete independent
  intermediate fixtures for actual gometh/gsameth consumers.
- [ ] Execute EN-03 to EN-06: named mapping, probe/multi-gene correction,
  bias/PWF, qualified tails and full-family receiving/BH.
- [ ] Execute EN-07: prespecified statistical falsification. Carry EN-08
  performance, downstream shadow and operational qualification into P09-P12.

Exit: the selected enrichment implementation passes M0-M2 and its initial
statistical falsification. P09-P12 complete later maturity gates. Retain raw
upstream probabilities and the narrowly qualified zero-count receiver; no
blanket clipping or alternative method disguised as compatibility.

### P09 — Qualify robustness, packaging and portability

- [ ] Apply the migration plan's fault-oriented matrix: properties,
  differential tests, shrunk fuzz cases, targeted mutation and resource limits.
- [ ] Reuse current format/Clippy/coverage/dependency/docs gates; test supported
  feature combinations, MSRV/current compiler and no-default-features.
- [ ] Qualify actual supported architectures and thread budgets, error/state
  atomicity, reproducible outputs and documented unsupported cases.
- [ ] Review names, APIs, source licences, feature closure, public examples,
  scientific-contract versions, release metadata and dependency provenance.

Exit: independently reviewed supported-method/feature/platform matrix.
No unsafe/FFI, new crate, runtime or dependency without an actual need.

### P10 — Inherit the central harness

- [ ] Receive the central F04 implementation before advancing consumer pins.
  Verify exact source/file digests through the existing adoption mechanism.
- [ ] Demonstrate rejection of changed bytes, wrong versions, stale receipts
  and attempted override of local numerical gates.
- [ ] Execute rare-venomics consumer canary and an independently owned second
  actual consumer before generalising the reusable capability.
- [ ] Feed later upgrades and drift into existing repository-standards
  maintenance, preserving ownership and local workloads.

Exit: actual consumer receiving evidence. A central document or CI pass alone
does not establish harness rollout.

### P11 — Shadow, release and rollback

- [ ] Run the qualified candidate beside the accepted reference for a frozen
  eligible consumer; compare the complete export and downstream results.
- [ ] Demonstrate restart/interruption safety and rollback to the last accepted
  method/harness pins, preserving original and failed attempts.
- [ ] Complete independent exact-source review, all required hosted/provider
  checks, release reproducibility and documented method/platform limitations.
- [ ] Change a default only through the existing reviewed receiving process.
  Keep experimental crate publication off until release is authorised.

Exit: bounded consumer release accepted. Scientific, clinical and data
publication decisions retain their separate authority and evidence.

### P12 — Sustain maturity and reconsider later libraries

- [ ] Freeze an observation window and bounded recurring workloads; assess
  regression sensitivity, false alarms, resource drift and artifact retention.
- [ ] Perform one real dependency/reference update and rollback rehearsal.
  Requalify affected methods, features and consumers.
- [ ] Document end-to-end benefit, maintenance cost and unresolved limitations.
  Do not claim frontier-level robustness from a checklist or test count.
- [ ] Reassess the [later-library roadmap][migration] only when its stated
  consumer/measurement trigger is met; archive completed bounded work.

Exit: sustained observed evidence for the declared scope, with maintained
fallbacks and honest open parent/scientific requirements.

## Existing verification commands and evidence

The repository's [CI contract][ci] remains authoritative. Run source-bound
baseline before code changes and the complete candidate afterwards through
the hosted route. Existing commands include:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
python scripts/repo_context.py validate
python scripts/repo_context.py conflicts WP-T07-PERFORMANCE-RUST-01 \
  --changed-from origin/main
```

Run the context commands using the pinned project interpreter in the actual
workflow. Provide freshly observed PR metadata where required. Register exact
method/benchmark commands when implemented; this plan invents no runnable CLI.

For every accepted batch record exact base/head/tree, input/oracle/lock hashes,
commands actually executed, exit states, complete comparison denominators,
raw measurements, independent review findings, residual holds and actual
receiving-main evidence. A planning merge cannot mark P01-P12 executed.

[performance]: ../../../research/performance-engineering.md
[migration]: ../../../research/rust-migration-programme.md
[sesame-repair]: ../../../research/sesame-parity-repair-plan.md
[dependencies]: ../../dependencies.json
[ci]: ../../../research/ci-plan.md

## 19 December — first executable repair and migration package

The planning package was received through [PR #422](https://github.com/edithatogo/rare-venomics/pull/422)
at `ce764525f270483e677c9fb3fd90c10221768c4c`; its receiving Strict CI
[run 50439401523](https://github.com/edithatogo/rare-venomics/actions/runs/50439401523)
passed. The same WP-T07-PERFORMANCE-RUST-01 now owns implementation and
review repairs. Subsequent OpenSSF documentation at `47969442d67cce94f3c332eeb828d7d7c15c46dd`
is preserved; there is no overlapping open runtime candidate.

The bounded candidate implements SeSAMe D/P/B, beta-floor and mask-lineage
repairs; keeps original raw/Q/C behavior; and adds explicit complete-axis
background/control selection. Eighteen stage-fed synthetic cases are checked
against the unchanged pinned R numerical functions. Complete public EPIC and
EPICv2 technical replay uses the existing receiver and unchanged tolerances.
The C adapter separately repairs its sorted-address precondition after checking
the original paired vectors. Original legacy outputs remain reproducible.
No result is accepted from source inspection alone.

The new `meth-qc` crate implements the five HM450 summary metrics and exact
reference flags from native intermediate inputs. Its GPL-2.0-or-later licence
is explicit; existing Apache packages remain separate. The native detection
estimator, IDAT/control joins and sample-axis adapter remain qualified native
dependencies. The QC and enrichment contracts freeze exact source behavior;
complete enrichment intermediate export and a new enrichment numerical engine
remain open.

Validation uses existing free public hosted lanes, including the actual
installed native hook on the complete candidate, sanitizers, default Rust
checks, native MethylAid and stage-fed SeSAMe R oracles. Full-array mismatches
remain failures/held scope; no denominator reduction or tolerance widening is
allowed. Central measurement collection is independently received in
[repository-standards PR #590](https://github.com/edithatogo/repository-standards/pull/590)
before any consumer pin advances. Actual execution, independent review,
source-bound receiving and remaining limitations must be recorded before
closing this bounded increment. P01-P12 and scientific milestones remain
open where their broader acceptance evidence is absent.

### Retained execution observations for PR #424

These observations describe tested intermediate candidates. They do not
complete P01-P12 or accept a later source revision. Final protected integration
and receiving-main evidence belong in the
[PR #424 report](https://github.com/edithatogo/rare-venomics/pull/424).

- **Central inheritance received:** repository-standards
  `a08203278f0dc82dd7d1c4ccab71dff56b45c97b`, accepted and receiving tree
  `7ed2836f03e8e8cce4b307c8c9320a295382fcc9`.
  [Receiving run 50442159729](https://github.com/edithatogo/repository-standards/actions/runs/50442159729)
  ran 3,559 tests across 288 modules, with 79 skips and no failed, errored,
  crashed or timed-out modules. This receives the bounded common collector;
  consumer execution and broader measurement coverage remain separate.
- **Earlier numerical attempt:** candidate
  `82c7f99c75bb8b1d2bf673c4fee0ae78664c21e2`, tested merge
  `6abdfeb9ff3c1772fd3fe6d354b117bfa894521d`, passed the
  18-case/1,018-row pinned R stage oracle and every
  EPIC comparison: 866,553 probes, all six stages and all three implementation
  pairs. EPICv2 acquisition failed before comparison with connection refused.
  [Run 50442837613](https://github.com/edithatogo/rare-venomics/actions/runs/50442837613)
  remains a failed complete-platform attempt; EPIC alone is not two-platform
  acceptance.
- **Repeated numerical attempt:** candidate
  `59ba2fcd90b257d9409628fa9bd0407da7b489aa`, tested merge
  `13740c1b0f3613c25a6de070ca1a3e2ecf548b79`, exact tree
  `0a7eb1bd07912d8dc84cd087e30869d699725f57`, again passed the pinned
  stage oracle and complete EPIC. Every channel, mask and missingness check
  passed; continuous values retained the frozen tolerances. EPICv2 again
  failed during acquisition before any comparison command.
  [Run 50444021033](https://github.com/edithatogo/rare-venomics/actions/runs/50444021033)
  also passed the independent C address-order, sanitizer and legacy checks.
  Both technical arrays' complete raw values were separately checked by that
  C lane; this does not substitute for complete D/P/B parity.
- **Native QC and measurement:** the nine-assay/45-metric-row MethylAid
  comparison passed in
  [run 50442837569](https://github.com/edithatogo/rare-venomics/actions/runs/50442837569).
  Its initial eight-invocation A/A exercise completed with an inconclusive
  result, before the source/run-record review repairs. In
  [run 50444021077](https://github.com/edithatogo/rare-venomics/actions/runs/50444021077),
  native QC passed again, but the revised canary failed before collecting
  observations because the artifact API rejected the workflow's dot-directory
  path. The failed artifact is retained; it is not a completed canary.
  The repair uses an external immutable Git source reference and preserves
  the artifact API's existing path restrictions.
- **Current-base strict evidence:** the installed native-hook replay for the
  exact merge/tree above ran in
  [run 50444021029](https://github.com/edithatogo/rare-venomics/actions/runs/50444021029).
  Rust debug/release tests, documentation, Clippy, formatting, dependency and
  coverage gates passed. Patch coverage was 97% against the unchanged 90%
  requirement. The shared Python group ran 2,467 tests with four errors from
  the same workflow-reference defect and five skips; two Python files also
  required formatting. This full attempt remains failed, despite the passing
  individual gates. The next combined candidate must replay the full gate.

The integration repairs also preserve the three previously verified source
artifacts under explicit historical paths and refresh only the current
curated README identity. Tagged publication bytes, prior evidence hashes,
scientific readiness and the original numerical tolerances stay unchanged.

Complete profiling, independent timing cohorts, the native QC detection
estimator, enrichment implementation, wider platform support, downstream
shadowing and sustained maturity remain open. No measured speedup, default
backend promotion or scientific admission follows from these observations.

The repeated acquisition failures use the same source URLs and immutable pins
as the successful C lane. The continuation aligns the replay to pinned Python
3.15.2 and adds at most three same-source attempts with aggregate failure
records. Integrity failures and permanent transport failures are not retried.
The existing whole-replay deadline remains in force, and any incomplete
platform still fails the complete comparison. These repairs require a fresh
hosted execution; they do not retrospectively change the failed attempts.

### Complete-array and repaired consumer observation

Candidate `0830b2833fc844426f7e7d51197990e489bf2329` was tested as merge
`5d8e20762c70d682991db10e3953ea8aff2a9fc4`, exact tree
`d4217a928bf61b3f5c28fb3d622a1c3a25ab0447`.

[Native comparison run 50446225601](https://github.com/edithatogo/rare-venomics/actions/runs/50446225601)
passed the 18-case pinned R oracle and both complete arrays: 866,553 EPIC
probes and 937,690 EPICv2 probes, all six stages and all three C/R/Rust pairs.
Every mask, channel and missingness comparison passed, with no value over the
unchanged numerical tolerance. The receipt reports complete families and a
passed numerical comparison; parity acceptance, production admission and
scientific admission remain false. Acquisition succeeded on each first attempt
in this run, so retry behavior is established by the separate deterministic
controls, not inferred from this successful transfer. The C reference lane
also passed its full address-order, legacy and sanitizer checks.

[Native QC and consumer run 50446225593](https://github.com/edithatogo/rare-venomics/actions/runs/50446225593)
passed the 14 canary boundary tests, the nine-assay/45-metric-row native
MethylAid comparison and the actual repaired collector. All eight observations
completed and the evaluator retained one usable pair with an inconclusive
outcome. Artifact `17291699745` has SHA-256
`45eb148b8d529a54a498be8d92ac03d3371ce2f08c8c68c3a2da5765fefd62b3`;
its 14 files include the frozen definition, raw observations, evaluation and
research envelope. Definition, receipt and raw-observation run IDs agree.
The envelope records execution passed, science not assessed and publication
not published. The central schema verifier and durable preservation remain
explicitly unreceived; no speedup or method admission is asserted.

[Strict run 50446225609](https://github.com/edithatogo/rare-venomics/actions/runs/50446225609)
ran the full installed-hook verification. All 2,488 shared Python tests passed
apart from five declared skips; the separate 12- and 16-test groups passed.
Every Rust, coverage, dependency, type, format, contract and privacy gate
passed. The attempt still failed because the Python linter required explicit
binding of three loop values in two negative-test callbacks. Repository health
also flagged an invented wrong-checksum byte string. The continuation binds those
callback values and uses an equally invalid same-length test payload. No
production algorithm, source pin, comparison criterion or expected failure is
changed. The exact final candidate still requires full protected and
receiving-main verification, recorded in the PR report.

## 19 December — remaining-work integration

The prior PR424 increment is now archived with exact receiving evidence at
`conductor/archive/t07_performance_rust_increment1_20261219/`.
Continue the same WP-T07-PERFORMANCE-RUST-01; preserve all scientific milestone
states and the already received modular/reference work.

The next combined candidate includes native MethylAid detection and full HM450
sample/locus adapters; the GPL-scoped enrichment mapping/PWF/family/native-tail
receiver; Python/R/native profiling; a four-cell Rust compiler/architecture
matrix; the repaired authoritative central artifact verifier; the actual
limma-rust six-runner consumer; and preservation through the existing trusted
publisher. The linked performance and migration documents describe the exact
supported interfaces and residual method boundaries.

Source completion does not mark these execution gates received:

- [ ] Full current-base installed-hook, Strict, numerical and privacy checks.
- [ ] Full native QC and enrichment families with retained failed attempts.
- [ ] Both compiler versions and both architectures, all declared features.
- [ ] Actual diagnostic profiles and an independently qualified optimisation.
- [ ] Six independent limma blocks and all fixed harness failure controls.
- [ ] Source-bound original artifacts and immutable Hub readback.
- [ ] Actual 14-day observation, update/rollback and supported-domain review.

The independent urn recurrence stays diagnostic until its full native-tail
and decision comparison passes. The original native method remains available.
No time window, speed gain, scientific admission or release maturity can be
inferred from source implementation or a single successful workflow.

## 19 December — measured parser and oracle-convergence continuation

The preceding bounded implementation was received through
[PR427](https://github.com/edithatogo/rare-venomics/pull/427) at
`ab013e2c2a77da449a99a0340390f36260f7e39c`, tree
`feaaa4b947c185ded59c6868d21c952d22057334`. Its actual-main QC run50481691782,
SeSAMe run50481691821 and enrichment/profile run50481691780 passed their
declared engineering boundaries. This receives native detection and full-array
transport, mapping/PWF/native-tail receiving, diagnostic profiles and the
four compiler/architecture cells. It does not qualify the independent urn tail.

The central six-file closure is received at repository-standards PR604,
revision613422dc046d858c39866e61bea6dcab67ebdd7f; limma PR11 is received at
d4d1d13652f5ba7f93117f4b11cb1ec9929d4974. Six runner jobs exist, but the
observed3+2+1 hardware/runtime split leaves the comparisons inconclusive.
Physical independence is not established by different job identifiers.

The exact approved eight-archive performance selection completed immutable
preservation in
[run50487989228](https://github.com/edithatogo/rare-venomics/actions/runs/50487989228)
at publisher source66feb3bd6c807fc71b86689975454cfbfda42cf4.
Hub commit
[0fe91f9b3522e23682977e3c463339b2c702ae78](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/0fe91f9b3522e23682977e3c463339b2c702ae78)
holds25 verified objects/2171105 bytes, including eight unchanged original
archives and their separate preservation records. Original worker claims are
preserved. The full mixed native-reference archive is still outside that
approved selection, pending its own source/attribution review.

This substantive continuation remains within WP-T07-PERFORMANCE-RUST-01.
T08 PR437 retains its live shared publisher, assurance and package-record
reservations. The present writers edit only the already reserved T07 Rust,
profile, workflow and plan paths. Final reconciliation of the PR427 archive and
package branch record must preserve that serial handoff; it cannot restore a
stale metadata snapshot or create a competing publisher.

### Executable acceptance for this continuation

1. Remove measured temporary detection-table/identifier allocations with borrowed
   slices of validated immutable input. Emit detection probabilities directly to
   the existing writer using the unchanged 17-digit exponential format and NA
   marker. The received 100000-locus DHAT profile attributes 6493637 allocated
   bytes and 299798 blocks to that probability-formatting callsite; this is
   allocation turnover, with zero contribution at the recorded global peak.
   Preserve full syntactic validation before semantic parsing, complete ordered
   axes, numerical implementation and exact error precedence. Exercise the
   example's real parser and complete-output tests explicitly.
2. Build baseline66feb and the candidate on the same free public runner with
   Rust1.95.0, locked dependencies and matching release/debug-symbol settings.
   Freeze the protocol before observation. Compare all detection/background
   export bytes for10000/100000 invented loci, three designs and64 controls.
   Retain one warmup and three alternating AB/BA uninstrumented repetitions.
3. Record both actual DHAT heap profiles. Require no increase in cumulative
   allocated bytes/blocks or global-peak live bytes on the fixed100000-locus
   workload. Sum per-site bytes at the common global peak; never sum unrelated
   site maxima. Preserve raw resource logs and source/binary/input/tool hashes.
   One hosted block supports no timing-significance or throughput claim.
4. Retain all native default and precision1e-12 tail columns and unchanged
   qualification predicates. Add complete-family stricter requested precision
   and direct-tail versus p+d diagnostics to test native convergence. Missing
   native values remain explicit held/error observations. Change neither the
   Rust recurrence nor a frozen tolerance on the basis of a suspected cause.
   Run50491064765 retained120 Rust/native differences after native precision
   requests converged at1e-14/1e-16. Investigate five explicitly exploratory
   cases selected from that retained run: GO:0050789, R-HSA-1643685, GO:0019637,
   GO:0005929 and GO:0042826. The independent test oracle uses Decimal backward
   conditional-tail arithmetic at80/120 digits, exact binary64 odds and the
   original integer threshold, with exact small-urn and central-hypergeometric
   controls. Preserve every original full-family comparison. These selected
   cases diagnose a discrepancy; they cannot qualify a replacement backend.
5. Independently qualify actual limma crate packaging and named consumer outputs
   at its own repository boundary. Reproducible packaging does not count as an
   actual dependency-update/rollback cycle.
6. Execute the exact-current-base native hook, full Strict/privacy/provider
   checks, native QC, complete original enrichment family and supported
   compiler/architecture combinations. Independently review changed source and
   observe receiving-main results before claiming delivery.

The14-day limma window remains20December2026–2January2027; assessment is
3January at13:17 Australia/Brisbane. No present push, packaging exercise or
diagnostic profile earns a scheduled observation day. Supported-domain,
shadow/default-backend, real update/rollback and scientific admission remain
their original separate evidence gates.

## 20 December — supported-family, consumer and retention gates

Continue the same active work package from received PR427 and PR438. The
current inspection baseline is
`d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a`. Its existing Strict and assurance
runs pass; the preceding numerical source and all original failures remain
bound to their actual PR/main receipts. The following acceptance is fixed
before execution of this continuation.

### Complete independent tail bounds

Extend the existing test-only backward conditional-tail oracle to every
ordered native term. Retain all 24,992 input dispositions: 15,995 tested terms
and 8,997 sets without genes in the tested universe. Exact binary64 odds and
the original integer threshold define each request. No change to the Rust
recurrence, native tails, original families, tolerance or five-case diagnostic
is authorised by this test extension.

Use 80-digit Decimal arithmetic with explicit outward rounding at every
weighted expectation. Exact terminal/support states and integer weights
derived from the exact binary64 ratio support an induction enclosing the
mathematical result. Separately qualify the enclosure with exact rational
small-urn paths and central-hypergeometric controls. Agreement between two
precisions is not substituted for an error bound.

The full report must include every input in original order, bounds, actual
Rust/native observations, failed/unavailable states and complete per-family
BH/decision comparisons. Receive actual Rust recurrence FDR exports; do not
recalculate candidate values in the independent oracle and label them Rust
outputs. Outward BH bounds use coordinatewise monotonicity and separately
tested tie/permutation behavior. A bound spanning a decision threshold is
held. Preserve the original absolute-OR-relative 1e-12 comparison and report
native discrepancies independently.

The existing per-request limits remain: at most 1,000 draws, 200,000 state
updates and population 2,000,000,000. Add a 50,000,000-update aggregate budget.
The full-family command is limited to 1,200 seconds inside a 22-minute step;
the existing 45-minute job limit remains. Resource exhaustion or a partial
family fails this gate. The complete frozen fixture is a bounded mathematical
qualification, not universal supported-domain proof, native drop-in
compatibility, a default-backend decision or scientific admission.

### Actual QC screen shadow boundary

Reuse the existing assay-only sample-screen validator. Extract its current
four-column, five-ordered-metric validation into one helper still called by
the native receiver. Exercise native, Rust-projected and restored-native
screen files through that same helper, using the already approved single
HM450 technical input and its two transport positions. Retain all five
values, original thresholds/flags and the complete native DP denominator.

Require exact sample/metric axes, thresholds and flags and the existing
continuous comparison. Verify restored native bytes and repeat the actual
consumer check. Meaningful malformed, nonfinite, duplicate, missing, ordering,
threshold and DP-domain controls must fail. Retain original diagnostic flags;
method agreement does not admit the sample. This receives only the named
screen boundary, received with the complete same-run QC source/array artifact;
its standalone JSON does not authenticate the upstream producer. It does not
execute the full private cohort, switch a
production backend or substitute for full consumer/scientific acceptance.

### Observation, maintenance and source preservation

The limma observation workflow is active and correctly implements the frozen
20 December 2026 through 2 January 2027 window, with assessment on 3 January
at 13:17 Australia/Brisbane. It anchors the first actual scheduled attempt,
including failure, and requires the complete window, at least ten qualified
days and six comparable blocks per runtime stratum. Preserve missing/failed
days, runtime/source drift and inconclusive hardware splits. Leave the
observed limma source untouched during this window; manual/push runs and
same-day retries earn no observation day.

The six inherited repository-standards files on current central main are
byte-identical to received revision
`613422dc046d858c39866e61bea6dcab67ebdd7f`. Keep that pin. A semantic-zero
update or an incompatible older closure cannot satisfy the genuine
update/requalification/rollback gate. Exercise it only for a justified actual
producer/reference/runtime change with its accepted fallback preserved.

Advance the existing reviewed one-canary preservation batch through the
existing publisher after its explicit upload approval and current-main
checks. The mixed native-reference archive requires a separate exact
source/attribution companion and reviewed format: original archive bytes,
upstream code licences/notices, GO and annotation source metadata and Reactome
version-specific terms. Do not relabel that archive as a synthetic canary,
raise the canary's bounds or create another publisher. Keep public technical
qualification, source rights and scientific admission distinct.

Reconcile accepted PR427/438 increments with their actual receiving evidence
in this substantive package. Return only the explicitly transferred T07
metadata reservation; retain T08/T09's remaining publisher and source-intake
ownership. Preserve the PR424 archive and all canonical milestone states.

### Source-specific native archive receiving

Add one dormant `rv_p1_reference_v1` profile to the existing performance
evidence adapter. It is restricted to original artifact 17315793746 and its
exact 137-member identity inventory. Its separate purpose and per-format
16 MiB archive, 80 MiB expanded and 56 MiB member limits do not alter any
synthetic canary or limma limit. Only the six known empty original members
may have zero bytes. A partial, substituted or mixed-format plan fails.

The separate companion binds every original member hash, applicable source
and mechanical change, NOTICE and seven full licence texts. Require tracked
source paths and exact bytes for every published companion object. Ten later
installed-metadata outputs and the two existing generator/manifest boundary
records are retained as twelve bounded original UTF-8 records. Link them to
their own successful main-push producer and require all 23 predeclared
original-export comparisons. Matching exports do not recover historical
SQLite hashes or upstream source dates that the original worker never kept.
Keep those historical fields unknown even after a later equivalence review.

Keep the companion held until its source-specific independent review and
receiving conditions are actually satisfied. A held native selection must
fail before provider queries, authentication or transfer. Preserve the
active one-canary plan unchanged. This code increment grants no new upload
authority. The existing sole publisher must copy the unchanged original ZIP
and the complete separate companion, enforce no-overwrite/CAS and verify all
objects at an immutable destination revision. Native-reference receiving
has no research measurement envelope: report that validation as explicitly
not applicable and `measurement_complete=false`; empty envelope checks are
not a passed measurement or performance acceptance.

Run the focused preservation-adapter lint, format and contract tests before
the expensive native reference stage in the same existing P1 workflow.
Retain their logs and declared timeout; a failed local contract prevents that
attempt from spending its native-computation budget. Full Strict and source
receiving gates still run independently.

### First hosted attempt, before final repairs

The first complete-family result was received from P1 run
[50559536872](https://github.com/edithatogo/rare-venomics/actions/runs/50559536872),
checkout `ecdd51fd81d7f246310f44ac6dd47768a1354743` and head
`c5229dbe9ed6523f280d953d7a1df7990e213706`. Artifact 17339183562
is 11,076,105 bytes, SHA256
`b04984ee3f5ca354fccd4bcd3fbe286b765345bbef3eb004a9ee6ab205229d9e`.
All 15,995 tested Rust probabilities and adjusted values passed the independent
outward bounds at the unchanged tolerance, across all 24,992 original ordered
dispositions. The maximum guaranteed probability error was approximately
1.795e-15. The 120 finest-native residuals remain visible. Every actual Rust,
raw-native and received-native adjusted value was exactly one, so this fixture
does not qualify nontrivial adjusted values or the significance threshold.
The final increment adds explicit coverage reporting and separate exact
positive controls, including actual Rust BH-to-writer-to-receiver checks.

The same artifact retained all twelve source-closure records. All 23
predeclared exports matched the original archive byte for byte. This PR
observation does not satisfy successful-main receiving or recover historical
full-database identities. The overall P1 attempt failed only the two Rust
1.95 formatting hunks; its numerical result is retained without treating the
workflow as passed. Strict run 50559555268 at the next metadata-only head
passed 42 of 44 checks, with duplicate work-package evidence and the same
formatting hunks outstanding. The final increment repairs those findings;
its exact source must pass all required hosted gates afresh before merge.
