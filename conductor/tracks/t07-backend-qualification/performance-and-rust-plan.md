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

Start with the [reconciled programme and owner mapping][rust-reconciled].
The E1–E6 intake and reusable-omics catalogue feed the existing P01–P12
programme; they are not separate implementation queues.

[rust-reconciled]: #bounded-implementation-sequence-and-owner-mapping

## 27 December 2026: current completion boundary

All ten original T07 milestones remain complete in the canonical
[dependency graph][dependencies]. The active work package covers the later
P01-P12 performance and Rust extension; it does not reopen the accepted native
first-CpG route. Historical dated entries below retain their original source,
qualification scope and failures.

The reviewed native-reference preservation is now received through
[PR501](https://github.com/edithatogo/rare-venomics/pull/501), main
`6eea34ccf71e87a8b059420de7234faa8698d26a`. Main
[Strict52051986248](https://github.com/edithatogo/rare-venomics/actions/runs/52051986248)
passed all 44 checks, including 496 publisher tests, and
[P1 run52051986268](https://github.com/edithatogo/rare-venomics/actions/runs/52051986268)
passed all five jobs. The installed-hook replay passed on the same tree.
The later explicit
[publisher52054815259](https://github.com/edithatogo/rare-venomics/actions/runs/52054815259)
received all 13 objects, totalling 10,072,281 bytes, with matching dry-run,
publication and immutable readback inventories at
[Hub revision544e5247](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/544e5247fb01bba466e7888472567cc19ee3afc7).
The original archive and fixed prepublication companion remain unchanged.
This completes that preservation increment; it is not another pending transfer.

PR511 implements the independent finite-null calibration correction and
the bounded known-truth experiment described below. Two hosted attempts
completed engineering receiving but left the statistical question inconclusive
because the fixed work budget left cases unrun. The same package now adds
disjoint execution of the existing case set; repeated partial attempts are not
pooled. Broader supported-domain replacement, a justified dependency update
with rollback and the prospectively frozen observation evidence retain their
separate criteria.

The subsequent disjoint runs completed the fixed experiment. In PR511,
runs 52105432080, 52110884265 and 52119000090 returned the same 23 result
tables as [main run 52121175200][en-received]. Count the 3,072 fixed cases
and 33,792 set outcomes once. The seven completed batches from cancelled
run 52114164386 agreed on their 2,688 cases and earned no further credit.

Six of seven primary endpoints met their criteria. The combined strong
threshold endpoint had 99 events in 128 cases. Its simultaneous interval
(66.00% to 86.41%) crosses the required 80%, so the overall result remains
inconclusive. The 14,522 diagnostic differences changed no Benjamini–Hochberg
decisions in this experiment. This does not establish numerical equivalence.
Retain the reference method and all 120 discrepancies from the separate
native comparison. The [receiving evidence][en-disjoint] records the runs,
archive identities, table hashes, partial attempt and endpoint results.

[en-received]: https://github.com/edithatogo/rare-venomics/actions/runs/52121175200
[en-disjoint]: ../../../research/qualification/t07-evaluator-rollback-2026-12-27/qualification.json

The 20 December through 2 January observation window is assessed on
3 January 2027 at 13:17 Australia/Brisbane. Only eligible scheduled,
source-matched observations count; an assessment date does not promise a pass.

## 26 December 2026: Rust expansion review intake

### Purpose and receiving boundary

The owner asked whether to replace ageing VenomSeq with a proposed
`VenomSeq-rs`, then whether the existing Rust code should incorporate other
capabilities first. This intake preserves the assessment for another agent to
consider from a different perspective. Its recommendations are provisional.

Continue `WP-T07-PERFORMANCE-RUST-01`. Root is the sole writer and integrator
for this existing plan path; the next reviewer is read-only. This increment
changes only this plan. It creates no implementation reservation outside this
path, new work package, canonical milestone, backend selection or scientific
admission. The package's existing branch/PR entries retain their historical
meaning; the new review candidate is tracked by its ordinary PR evidence.

Inspection baseline: `2592370183b5ddb314a0e698d7ad195f107b4a4a`.
Integration baseline: `9571dc4e885f96c14c38b1b21ed569aad0936f66`, after
PR #488. The intervening change preserves the numerical Rust and T06 consumer
sources cited below, but changes surrounding source and execution evidence.
Recheck current main, open PRs, path ownership and actual evidence at review
start. Historical source agreement is not current scientific acceptance.

The bounded acceptance here is a discoverable, source-linked decision brief
with alternatives and a next-agent task. Existing hosted documentation,
Conductor, strict and native-hook receiving checks still apply. Numerical
execution and scientific review are not part of this documentation receipt.
All later tests and analyses remain on GitHub Actions under current policy.

### Findings that change the initial replacement question

The inspected T06 route uses deposited VenomSeq data, including GSE126575,
and repository-owned [design][rx-design] and [benchmark][rx-benchmark]
scripts. The relevant manifests and four frozen Python dependency locks do
not import or declare the upstream `venomseq` package. The benchmark workflow
qualifies synthetic examples. The [VenomSeq-specific N1][rx-n1] is prospective
and not frozen; that status does not reopen other completed T06 studies.

The inspected upstream [VenomSeq code][rx-upstream] is old. Its [main module
imports][rx-upstream-imports] include packages omitted by the [package
declaration][rx-upstream-setup], and its [test file][rx-upstream-tests] checks a
placeholder function. These are static source findings; the inspection did
not execute an installation or establish a runtime failure.
Its age therefore does not itself
identify an installed dependency to replace in this repository. An exact-name
search did not establish an existing public `VenomSeq-rs`; treat the name as a
proposal and recheck upstream availability before selecting a dependency.

A faithful original count-to-signature analysis and the repository's current
descriptive benchmark are different contracts. Recovering the exact original
design, preprocessing and reference behaviour would precede any compatibility
claim. Keep the deposited inputs and provenance irrespective of implementation.

### Existing Rust implementation inventory

The [SeSAMe workspace][rx-workspace] already has five members, with a separate
[catalogue package][rx-catalogue]. These are implemented capabilities, whose
accepted scope must still be read from their specific receiving evidence.

<!-- markdownlint-disable MD013 -->
| Existing component | Relevant implemented boundary |
| --- | --- |
| `meth-types` | Named axes, checked dense views, flags and value origins; observed methylation views and scales. |
| `meth-io` | Checked IDAT v3 and compressed input reading, probe/control assembly and identity checks. |
| `meth-preprocess` | Q/C/D/P/B stages, masks, corrected values, replicate handling, summaries and named limma exchange. |
| `meth-qc` | Raw MU/control summaries, negative-control detection, five HM450 metrics and bounded array receiving. |
| `meth-enrichment` | Probe/gene mapping, fractional weights, probability weighting, sets, full-family BH and native-tail receiving. |
| `tools/catalogue` | Source metadata intake, sample contracts, curated ontology context and bounded known-call pharmacogenomic lookup. |
<!-- markdownlint-enable MD013 -->

Do not count these as missing modules. The [PR #427/#438 archive][rx-receiving]
receives bounded numerical, preprocessing, portability and allocation work;
its production and scientific admission flags remain false. PR #443 later
merged the complete-family and QC-screen continuation at
`d8677ac367e10e359c8a64f4a0078760747292ce`. Its successful main-push P1,
native-reference and HM450 runs are [50599410143][rx-p1-run],
[50599410225][rx-reference-run] and [50599410223][rx-qc-run].
Those are distinct evidence, not an extension of the older archive by
inference. Some other checks were failed or cancelled. There is no blanket
claim that the active performance/Rust programme is complete.

### Ranked proposals for challenge

E1–E6 below are review labels, not new Conductor milestones. The order is the
initial assessment, not a committed implementation queue. For every item,
compare keeping the current implementation, a small change in its current
language, a bounded Rust extension, reuse of an external qualified component,
and deferral. Identify an observed correctness, maintenance, deployment or
performance problem before choosing a language.

Preserved counterproposal from the preparation review: assess E2 first because
it has observed duplication in current consumers, while E1 still needs an
identified consumer that exceeds the existing boundary. The next reviewer
should decide the order from current demand and total maintenance cost.

#### E1: Complete-run adaptation around bounded QC

The current [HM450 receiver][rx-qc] permits at most 16 assays and 8,000,000
cells per batch. Its metric calculation is per assay; the batch maps those
calculations over ordered assays. A consumer that exceeds that boundary could
reuse the receiver in bounded batches, with one complete-run manifest and
atomic final receipt. Preserve unique identities, order, original hashes,
every assay's outcome and explicit incomplete/failed runs. Raising the limits
alone would not establish a safe complete-run contract.

First establish whether a current admitted consumer actually needs this
adapter. Existing orchestration may already meet the need more simply. The
native array fixture uses one HM450 technical input in two transport
positions, not two biological replicates. Broader distinct technical inputs
and any EPIC QC scope need their own qualification; accepted EPIC
preprocessing does not establish EPIC QC equivalence.

This batching argument is specific to per-assay QC. Cross-assay normalization,
empirical-Bayes fitting, probability-weighting estimation and complete-family
multiplicity calculations need their own global or frozen-summary contracts,
potentially multiple passes. Do not infer chunk independence for those methods.

##### E1 decision — 27 December 2026

**Demand assessment complete: retain the existing native whole-run route;
defer a new Rust complete-run adapter.** This resolves E1's explicit
demand-first review. It does not report the proposed Rust wrapper as
implemented, qualify a new cohort or complete the wider T07 programme.

The inspected source is `0ac670bfe6428c835e607bea0228f6930a729487`.
Three separately scoped read-only agents examined demand/callers,
computational contracts and ownership/receiving. No named production Rust
consumer exceeding the current bounds was established. The strongest
alternative is the existing native per-assay route, with a small producer
adapter only if a later caller demonstrates a need.

**Evidence and decision.**

- The [Rust receiver][e1-array] retains both limits: 16 assays and 8,000,000
  cells. Its calculation maps per-assay QC over the exact ordered axis.
  The cell budget can constrain a batch below 16 assays. Reviewed callers
  use [array_fixture][e1-fixture] for technical qualification; it declares
  that it is not a production admission command.
- The named larger workload already has an [actual native execution
  record][e1-execution]: all 40 selected assays completed with exit zero and
  no failed attempts on 10 December. Its 408,966 eligible measurement rows
  per assay belong to the downstream probe-QC output, not the full
  MethylAid detection denominator. This historical receipt is not a new
  execution or Rust qualification.
- [cohort_native_qc][e1-native] already dispatches the complete selection,
  retains attempted-assay outcomes and output hashes, continues after
  ordinary failures, and checks bound inputs/sources again.
  [cohort_qc_orchestration][e1-orchestration] adds the 40-assay freeze,
  22-plus-18 cohort grouping, two bounded workers, runtime/input identities,
  complete cache validation and reuse. A completed cohort cache is renamed
  into place only after receiving its full output.
- The actual integration caller is
  [studies_orchestrator.private_adapters][e1-caller]. The current
  [execution guide][e1-route] retains
  `approved_hosted_private_route_unavailable` for the private replay in
  Actions. The historical private run/cache supplies no exception to the
  current hosted-only and no-local-retention policy. A new Rust wrapper or
  Nextflow task would not resolve that missing execution route.
- Existing [native-wrapper tests][e1-native-tests] and
  [orchestration tests][e1-orchestration-tests] cover all-40 dispatch,
  partial failure, interruption, input/runtime drift and cache reuse.
  Source inspection establishes these test definitions; this review does
  not claim a fresh private-cohort run or new numerical results.

**Limits retained.** The numerical Rust API returns a complete batch or an
error, but that is not atomic filesystem publication. The fixture streams
its files after calculation. The reviewed version could leave partial
files after a late write failure. The P09 repair below addresses that
fixture separately.
The native wrapper writes JSON to an exclusively created file; it does not
establish crash/power-loss atomicity. Its interruption receipt contains
attempted assays; unattempted assays are derived from the full selection.
Atomic promotion of a completed cohort cache does not remove those limits.

The Rust array boundary implements the MethylAid detection/sample screen.
The full native consumer also performs separate SeSAMe QCD, pOOBAH/noob,
probe masks and exclusions. Larger Rust batches would not qualify
replacement of that complete consumer. Preserve both denominators,
all original thresholds and the existing scientific/adjudication evidence.

**Reopening trigger.** A named eligible consumer must select the Rust method
and demonstrate an unmet complete-run need. Before implementing its smallest
adapter, freeze the exact input/reference identities and global assay order;
choose partitions under assay, cell and decoded-byte budgets; distinguish
sample-screen from full probe-QC outputs; specify failed and unattempted
dispositions plus atomic completion semantics; and qualify the complete
declared output family against the independent reference. Use the approved
execution route and existing owner. Do not raise numerical limits, change
backend defaults or infer broader platform/biological qualification.

Root retains this one-file decision within
`WP-T07-PERFORMANCE-RUST-01`. RD runtime owners retain the existing
orchestration code; no code or package-record reservation transfers.
`dependencies.json` is unchanged. E2 remains the next independent
assessment, with its small same-language helper alternative preserved.

The prior intake merged in [PR #489][e1-pr489]. Its first receiving
[Strict run][e1-initial-strict] failed on two Markdown line lengths;
[PR #491][e1-pr491] repaired only those line breaks. The inspected base has
successful [Strict][e1-base-strict] and [assurance][e1-base-assurance] runs.
Preserve the original failure. This new decision still requires its own
exact-current-base review, installed-hook replay and receiving checks.

[e1-array]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/tools/sesame-rs/crates/meth-qc/src/array.rs
[e1-fixture]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/tools/sesame-rs/crates/meth-qc/examples/array_fixture.rs
[e1-execution]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/research/qualification/t01-selected40-qc-execution-2026-12-10.json
[e1-native]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/scripts/cohort_native_qc.py
[e1-orchestration]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/scripts/cohort_qc_orchestration.py
[e1-caller]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/scripts/studies_orchestrator.py
[e1-route]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/research/experiments/rare-disease-orchestration.md
[e1-native-tests]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/scripts/tests/test_cohort_native_qc.py
[e1-orchestration-tests]: https://github.com/edithatogo/rare-venomics/blob/0ac670bfe6428c835e607bea0228f6930a729487/scripts/tests/test_cohort_qc_orchestration.py
[e1-pr489]: https://github.com/edithatogo/rare-venomics/pull/489
[e1-initial-strict]: https://github.com/edithatogo/rare-venomics/actions/runs/51962866465
[e1-pr491]: https://github.com/edithatogo/rare-venomics/pull/491
[e1-base-strict]: https://github.com/edithatogo/rare-venomics/actions/runs/52006308942
[e1-base-assurance]: https://github.com/edithatogo/rare-venomics/actions/runs/52006308956

#### E2: Shared descriptive robustness after study-specific transformation

The clearest current duplication is in the [four-donor host-response
consumer][rx-host] and [eleven-person VIT consumer][rx-vit]: mean, median,
range, sign counts and omission-based mean sensitivity. A small shared Python
helper is a serious alternative to a Rust implementation. Compare total
qualification, build, deployment and maintenance costs. Speed is one possible
benefit, not the only acceptable justification for a bounded Rust component.

The shared calculation begins only after each study's specified transform:

- GSE287744 has 24 assay cells from four donors and six conditions. The
  deposited nonnegative Decimal measurements, exact inclusion calculation,
  per-assay relative-abundance transform and time-matched contrasts remain in
  its adapter. Do not relabel all deposited measurements as integer counts.
- GSE92866 uses 22 paired arrays from eleven people within 59 deposited arrays.
  Its author-normalized log2 RMA values are subtracted directly. Preserve all
  18,487 features; add no count transform, normalization, filter or imputation.

Preserve the mandatory four-donor and eleven-person cardinalities at their
consumer boundaries, pairing, complete feature families, denominator, output
labels, the existing 1e-12 zero tolerance and undefined states. Decimal or exact
arithmetic used for inclusion decisions must survive a language boundary.
The omission calculations operate on existing contrasts; they neither refit
preprocessing nor provide population inference, bootstrap uncertainty or
independent replication. Keep independent audit/reference implementations
independent of the production helper.

The VenomSeq benchmark's rank, direction, MAE and RMSE summaries are a later
possible consumer. Its prospective state is a weaker trigger than the two
already implemented scientific consumers above.

##### E2 decision — 27 December 2026

**Assessment complete: retain the two frozen Python consumers; defer shared
production extraction and a Rust port until a concrete need justifies their
qualification cost.** This closes the next assessment recorded in the E1
decision. It completes the bounded E2 decision, not a shared implementation
or the wider T07 programme.

Inspection used `8b0a395665fb1570ac08abc5fe0e59900b9c7a6a`. Three separate
read-only agent contexts examined numerical contracts, validation/reuse and
ownership/receiving. The initial arithmetic-only recommendation favoured a
small Python helper. Tracing the frozen source and receipt contracts changed
that recommendation: matching arithmetic alone does not justify disrupting
the qualified execution routes. No defect, observed divergence, repeated
correction burden, deployment constraint, measured bottleneck or new caller
requiring this interface was established by this source audit.

**Reusable boundary identified.** The [T06][e2-host] and [VIT][e2-vit]
summaries share the following calculation after their different transforms:

- Compute `statistics.fmean`, median, minimum, maximum and range.
- Classify a value as zero when `abs(value) <= 1e-12`; count positive,
  zero and negative inputs. Both signed threshold values are zero.
- Compute each omission mean with a separate `statistics.fmean` over the
  original ordered tuple with one element removed. Retain the minimum and
  maximum omission means and the largest absolute shift from the full mean.
- Report stability only when all omission means and the full mean have one
  direction category. Report reversal only for a positive-to-negative or
  negative-to-positive change. These flags are not complements: a transition
  between zero and nonzero can make both false.

A future helper must preserve dictionary/CSV field order and existing result
types, the exact four-donor/eleven-person checks and their error messages,
and the `donors` versus `people` labels. Keep study-specific transformations,
feature eligibility, pairing, complete families and empty-family behaviour
in the adapters. Preserve the current per-omission arithmetic: subtracting an
omitted value from a floating total can change rounding and direction near
zero. Optional private omission rows remain part of each study's complete
output contract.

**Alternatives and total cost.** These are source-based engineering
judgements; no new timing or deployment experiment was performed.

<!-- markdownlint-disable MD013 -->
| Alternative | Present benefit and cost | Decision |
| --- | --- | --- |
| Retain both current Python summaries | Keeps the independent qualification and current execution identities; small, known duplication remains. | Choose now. |
| Extract a small Python helper | Removes duplicate arithmetic without a new runtime or third-party dependency, but changes frozen numerical source and receipt provenance in both lanes. | First extraction option if a concrete need reopens E2. |
| Add a bounded Rust implementation | May later provide a deployment, maintenance or performance benefit; also needs a qualified boundary, build/distribution path and both source closures. | No demonstrated advantage for these current summaries. |
| Reuse an external package | The current code already reuses Python's standard-library statistics. Another package would still need the exact labels, omission semantics and source qualification. | No missing capability established. |
| Add an unused prospective helper | Demonstrates an interface but leaves both active copies and adds another implementation to maintain. | Defer until an active caller is selected. |
<!-- markdownlint-enable MD013 -->

**Existing validation remains valuable within its recorded scope.** The
[T06 tests][e2-host-tests] independently compute transformed means with
70-digit Decimal arithmetic and exercise exact inclusion, complete families,
axes and empty states. The [VIT tests][e2-vit-tests] use an independent
Fraction oracle for the numeric summary fields and exercise pairing,
directions, full feature families and export boundaries. The archived
[VIT oracle][e2-vit-oracle] separately computes rational summaries and
once-rounded binary64 direction behaviour; the [T06 review][e2-host-review]
records its independent complete-family arithmetic.

Those references remain independent. They are not automatic validation of
new helper bytes. This audit read source and recorded evidence; it performed
no fresh numerical qualification, source acquisition or scientific rerun.

**Why a function-only refactor is insufficient.**

1. Both original freezes bind the consumers and their numerical tests:
   [first-results freeze][e2-host-freeze] and [VIT freeze][e2-vit-freeze].
   The [first-results runner][e2-host-runner] and [VIT runner][e2-vit-runner]
   check those bindings before acquiring inputs.
2. The existing [requalification code][e2-requalification] accepts only the
   exact separately reviewed execution changes. Neither numerical consumer
   is in that finite set. Its [current-checkout tests][e2-requalification-tests]
   exercise the real frozen readers and reject a compensating source entry.
   A consumer-only extraction would correctly fail
   `unreviewed_code_or_evidence_change`.
3. The historical comparison requires every byte of all eight output files,
   including the two consumer receipts. Each receipt records
   `consumer_sha256`; refactoring a consumer changes that receipt even if
   every scientific CSV byte stays identical. An imported helper would also
   need its own exact source binding.
4. Both [first-results][e2-host-workflow] and [VIT][e2-vit-workflow] workflows
   trigger on main changes to their consumers. An unqualified extraction
   would start those lanes and fail before acquisition. Expanding the old
   execution-only allowlist or replacing historical receipt hashes would
   misstate the existing acceptance contract.

**Reopening trigger and required qualification.** Reopen for an active new
consumer needing this exact calculation, an observed numerical divergence,
repeated coordinated corrections, or a documented deployment/maintenance
benefit sufficient to justify receiving. Keep the small Python helper as
the initial extraction alternative; apply Rust preference only among choices
that satisfy the actual contract and integration need.

Before cutover, identify the exact new source closure, including the helper,
both consumer adaptations and affected runners/tests. Use a separately dated
source-compatibility review with the existing T06/T07 owners; preserve the
original freezes, execution-only addendum, independent oracles and historical
receipts. Specify scientific-output comparison separately from a finite,
explicitly verified set of new provenance fields. Retain exact scientific
CSV/schema and non-provenance result comparisons across both complete output
families; never report whole-receipt byte identity when provenance differs.
Keep a qualified historical replay/rollback route until the successor passes.

Qualification must include independent numeric expectations, even/odd median
cases, cancellation, both sides of the inclusive zero boundary, zero/nonzero
omission transitions, invalid cardinalities/nonfinite inputs, exact field
order/types and private/public omission consistency. Original references
must not import the production helper. Run the applicable complete-family
comparisons and exact-source checks in GitHub Actions, followed by independent
review, installed-hook replay, required hosted gates and receiving-main
verification. Numerical equivalence does not expand scientific admission.

Root records this decision in the existing T07 plan and compatible PR.
No implementation or package-record reservation transfers are needed.
Numerical code, bound tests, workflows, freezes, addenda, historical outputs
and canonical milestone states stay unchanged. The strongest alternative
remains a small shared Python helper if a named future need outweighs the
receiving cost; E2 is not scheduled again merely because duplication exists.

[e2-host]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/venomics_t06_results.py
[e2-vit]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/venomics_vit_results.py
[e2-host-tests]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/tests/test_venomics_t06_results.py
[e2-vit-tests]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/tests/test_venomics_vit_results.py
[e2-vit-oracle]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/releases/2026-12-11-venomics-vit-results/reviews/independent-oracle.py
[e2-host-review]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/releases/2026-12-11-venomics-first-results/reviews/t06-independent.json
[e2-host-freeze]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/analyses/venomics-first-results-2026-12-11/freeze.json
[e2-vit-freeze]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/analyses/venomics-vit-pilot-2026-12-11/freeze.json
[e2-host-runner]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/venomics_first_results.py
[e2-vit-runner]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/venomics_vit_run.py
[e2-requalification]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/venomics_requalification.py
[e2-requalification-tests]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/scripts/tests/test_venomics_requalification.py
[e2-host-workflow]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/.github/workflows/venomics-first-results.yml
[e2-vit-workflow]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/.github/workflows/venomics-vit-results.yml

#### E3: Add narrowly typed measurement contracts when a caller needs them

The existing [types][rx-types] already cover named axes, generic dense storage,
flags and provenance. The [observed-value view][rx-observed] is specific to
methylation beta values and log2 methylation odds. Review additions for count,
continuous, log-expression or paired-difference inputs only at a concrete
caller boundary, with explicit measurement units and transformations.

A local checked type may be sufficient. A shared crate should follow a useful
second consumer or a demonstrated deployment boundary, not precede it.
Preserve integer counts as integers and exact decisions where required.
Avoid forcing expression summaries into methylation-specific QC or starting
a universal omics matrix/inference framework.

Retain the current named exchange files where they suffice. First inspect the
T08 [expression][rust-expression] and [CPIC][rust-cpic] Silver implementations
added after this intake's original source snapshot, together with the existing
[schema registry][rust-silver-schema]. Extend their existing owner boundary
only for a demonstrated gap. Their materialization and reference projections
do not establish a new statistical method or scientific admission.

If a measured consumer requires another Arrow/Parquet exchange, reuse an
existing format engine and qualify axis order, nulls, values, masks and round
trips. A new serialization format or mandatory database is not a prerequisite.

#### E4: Extend enrichment qualification before adding another engine

The [enrichment implementation][rx-enrichment] already contains mapping,
weighting, complete-family adjustment and native-tail receiving. Potential
increments are supported platform/feature coverage, real consumer integration
and nontrivial families within explicit resource bounds. Read the latest
positive controls before declaring that adjusted-value coverage is missing:
the large native fixture has all adjusted values equal to one, but separate
nontrivial controls were subsequently added.

The diagnostic recurrence and native approximate tail are distinct method
contracts. Whole-fixture mathematical bounds do not establish universal native
equivalence or a default-backend switch. EPIC branches with invented inputs
are not independent native platform qualification.

Region-based enrichment is conditional on a selected frozen regional analysis,
reference build, coordinates, overlap and duplicate semantics. Existing
descriptive regional panels alone do not authorize a new inferential analysis.

#### E5: Reuse specialist engines only for a selected statistical question

The [post-QC design audit][rx-post-qc] already uses exact rational rank for its
small categorical designs. Port it only for a real integration problem, while
preserving exact estimability decisions; a generic floating-point rank test is
not a compatibility substitute.

Native count modelling and preranked enrichment are distinct future needs.
The inspected [rsdeseq2 contract][rx-rsdeseq2] and [rsfgsea manifest][rx-rsfgsea]
identify candidates for review,
not selected dependencies. These are static upstream inspections, without
installation or independent numerical execution. The [low-degree-of-freedom
specification][rx-low-df] describes a different dispersion-prior procedure for
one to three residual degrees of freedom. The inspected rsfgsea manifest
requires Rust 1.97.1, while this repository [pins 1.95.0][rx-toolchain].

Recheck current licences, supported design and numerical contracts. Assess
small-cohort method differences and compiler compatibility before a
compatibility claim. They are integration questions, not demonstrated
upstream defects; this intake approves no toolchain or method change.

Keep limma fitting with its existing producer owner. Preserve the frozen
20 December 2026–2 January 2027 observation window and 3 January 2027
assessment at 13:17 Australia/Brisbane. This intake earns no observation day,
dependency-update cycle or numerical acceptance.

#### E6: Keep orchestration and broad new methods conditional

The [analysis dispatcher][rx-dispatcher] currently registers two consumers,
`first-results` and `vit`. Planned interfaces are not additional production
engines; inspected T03/T05 method modules are synthetic qualification. Use
actual consumer readiness when prioritizing shared work.

Reuse the existing catalogue, source identities, versioned mappings and
workflow boundaries. Add identifier harmonization only for an observed
mapping gap, preserving ambiguous and one-to-many mappings. Retain GitHub
Actions execution and the existing trusted publisher. A workflow engine such
as Nextflow may orchestrate stable file/manifest interfaces without owning
the numerical core; assess the repository's existing Nextflow qualification
before recommending another adapter.

Defer new automatic normalization/batch correction, DMR engines, raw
proteomics, graph services, probabilistic/ODE frameworks, GPU paths and a full
VenomSeq rewrite unless a named scientific consumer and an unmet requirement
justify them. Existing component licence boundaries also remain relevant;
do not assume the workspace has a single interchangeable licence.

### Task for the next reviewing agent

Start from this section, the current package and the cited source files.
Use a fresh read-only review context and recheck intervening changes. Explicitly
challenge the initial priority order and whether any Rust expansion is needed.
Separate observed facts, engineering judgment and missing evidence.

For each E1–E6 item return:

1. The actual current caller/problem and source evidence, or an explicit lack
   of one.
2. A disposition: retain, small same-language change, bounded Rust extension,
   qualified external reuse, or defer.
3. The strongest competing approach, why it might be better and what evidence
   would change the recommendation.
4. The smallest receiving scope and existing owner, exact discrete invariants,
   continuous tolerances, independent reference and complete-output boundary.
5. Resource/deployment/maintenance implications, unresolved uncertainties and
   any required scientific design or source-use decision.

Conclude with a revised ordered recommendation and the next concrete bounded
work package increment, if warranted. Preserve dissent rather than converting
agreement into evidence. Do not change numerical code, frozen N1, backend
defaults, publisher configuration or `dependencies.json` during this review.
No new Rust crate or implementation task is approved merely by accepting this
planning intake. Keep future scientific, numerical, operational and source
admission decisions with their existing owners.

### Source index for this intake

Repository source links below are pinned to the inspection baseline. The
integration comparison above is narrow; review current consumers and their
receiving evidence again before implementation.

[rx-design]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/venomseq_design.py
[rx-benchmark]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/venomseq_benchmark.R
[rx-n1]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/conductor/tracks/t06-toxin/n1.md
[rx-upstream]: https://github.com/JDRomano2/venomseq/tree/da33865a3642a1f646745f08a767d570439668f0
[rx-upstream-setup]: https://github.com/JDRomano2/venomseq/blob/da33865a3642a1f646745f08a767d570439668f0/setup.py
[rx-upstream-imports]: https://github.com/JDRomano2/venomseq/blob/da33865a3642a1f646745f08a767d570439668f0/venomseq/venomseq.py
[rx-upstream-tests]: https://github.com/JDRomano2/venomseq/blob/da33865a3642a1f646745f08a767d570439668f0/tests/test_base.py
[rx-rsdeseq2]: https://github.com/deminden/rsdeseq2/blob/0fc186f6635351e5b25ad9d111d21f78275f0426/docs/native-supported-contract.md
[rx-low-df]: https://github.com/deminden/rsdeseq2/blob/0fc186f6635351e5b25ad9d111d21f78275f0426/docs/provenance/specs/low_df_prior_variance.md
[rx-rsfgsea]: https://github.com/deminden/rsfgsea/blob/ba42b76b7f7dd5834d26adb7f967344e9c601571/crates/rsfgsea/Cargo.toml
[rx-toolchain]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/rust-toolchain.toml
[rx-workspace]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/sesame-rs/Cargo.toml
[rx-catalogue]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/catalogue/README.md
[rx-types]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/sesame-rs/crates/meth-types/src/lib.rs
[rx-observed]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/sesame-rs/crates/meth-types/src/observed.rs
[rx-qc]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/sesame-rs/crates/meth-qc/src/array.rs
[rx-host]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/venomics_t06_results.py
[rx-vit]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/venomics_vit_results.py
[rx-enrichment]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/tools/sesame-rs/crates/meth-enrichment/README.md
[rx-receiving]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/conductor/archive/t07_performance_rust_qualification_20261220/receiving.json
[rx-p1-run]: https://github.com/edithatogo/rare-venomics/actions/runs/50599410143
[rx-reference-run]: https://github.com/edithatogo/rare-venomics/actions/runs/50599410225
[rx-qc-run]: https://github.com/edithatogo/rare-venomics/actions/runs/50599410223
[rx-post-qc]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/post_qc_design.py
[rx-dispatcher]: https://github.com/edithatogo/rare-venomics/blob/2592370183b5ddb314a0e698d7ad195f107b4a4a/scripts/scientific_tranche_pipeline.py

## 26 December 2026: reusable omics components and validation

### Decision and scope

The owner additionally asks how omics libraries can be classified into reusable
elements, whether robust submodules can support a wider library, how established
validation can be retained, what already exists in Rust, and how this relates to
Nextflow. This brief extends the E1–E6 review above in the same plan and package.
The recommendations remain subject to the actual consumer and evidence review;
accepting this documentation does not approve every candidate or a broad rewrite.

Build on the existing components, explicit method contracts and qualified
analysis recipes. Many methods share mathematical machinery, but a fixed set
of modules cannot guarantee answers to almost every omics question.
Measurement technology, study design, biological replication, identifiability
and reference information determine which compositions are meaningful.

Ponytail order: reuse the current function or upstream implementation; make a
small change at its existing owner; extract a common component when a concrete
second consumer or deployment boundary warrants it. Keep mature R, Python, C
and C++ engines as explicit supported backends where scientifically suitable.
Prefer Rust among suitable implementations under existing language policy;
do not make a port a prerequisite for already admitted scientific work.

### Classification for the next reviewer

These are logical responsibilities, not instructions to create seven crates.

<!-- markdownlint-disable MD013 -->
| Responsibility | Reusable element | Meaning that must remain explicit |
| --- | --- | --- |
| Question and design | Estimand, contrasts, pairing and sampling structure | Biological unit, eligibility, independent replication and identifiability. |
| Measurement semantics | Named axes, values, units, masks and references | Counts versus intensities/proportions; raw versus transformed state; specimen and subject identity. |
| Computational primitives | Arrays, linear algebra, probability, optimisation, sequence, signal and graph operations | Numerical conventions, supported domains and failure behavior. |
| Statistical methods | Likelihood, estimator, shrinkage, tests and uncertainty | Distribution/link, offsets, weights, priors and the actual null hypothesis. |
| Assay methods | Measurement correction, feature assembly and assay QC | Chemistry/instrument, annotation and platform-specific bias. |
| Analysis recipes | Ordered, versioned compositions for a stated question | Compatible inputs/options, complete test universe and validation split. |
| Execution and evidence | CLI, workflow adapters, resources and receipts | Exact implementation/input identities and bounded qualification scope. |
<!-- markdownlint-enable MD013 -->

The recurring mathematical families are sequence/combinatorial algorithms,
signal processing, regression, hierarchical inference, latent-variable models,
graph/geometric methods, hypothesis testing and prediction. They overlap.
Assembly, phylogenetics, metabolic models, structural methods and causal
questions may require additional specialist methods. Shared matrix operations
do not make those scientific procedures interchangeable.

Recombination requires an explicit contract at the existing caller boundary:

- Separate scientific method/version from implementation repository/revision,
  build and enabled options. Record whether a component is native Rust,
  a binding or a mixed-language application.
- Preserve ordered feature, assay, specimen and biological-subject axes;
  duplicate, ambiguous, one-to-many and unmapped dispositions; units, scale,
  censoring and missingness. Keep count and coverage denominators.
- Bind the actual design, contrasts, pairing, weights, offsets,
  normalization, shrinkage population, rank and residual degrees of freedom.
  Rust types can reject representation mistakes; they do not prove biological
  independence, absence of confounding or appropriate model assumptions.
- Bind immutable reference builds, annotations, masks and gene sets, plus the
  complete retained/tested feature universe and multiplicity procedure.
- State precision, exact discrete invariants, quantity-specific tolerances,
  seeds, convergence, nonfinite handling and unsupported/error states.
- Declare partition axes and globally estimated quantities. Estimate shared
  normalization or shrinkage parameters before conditional independent
  feature fits; gather the intended complete family before adjustment.
  Applying BH or fitting shared parameters independently to arbitrary shards
  changes the method. Keep fitted transforms and tuning within training splits.
- Return estimates, uncertainty, diagnostics and every relevant feature's
  disposition with source-bound evidence. A successful exit or significant-hit
  list alone is insufficient.

Retain existing file exchanges where adequate. Arrow/Parquet can serve tables
and results; sparse matrices, multidimensional arrays and raw assay formats
should retain suitable representations. This intake creates no universal
matrix format, schema implementation, plugin framework or generic inference
engine.

### Rust availability: discovery catalogue, not qualification

The 26 December documentation survey found candidates in **13 foundation
areas**. Of **14 method areas**, ten have representative implementations and
four have restricted coverage or infrastructure. These overlapping, differently
sized categories are a planning map, not a percentage complete, a crate count
or a count of independently validated methods. No candidate was installed,
benchmarked or numerically qualified by this survey.

Upstream documentation links below are discovery locators, often mutable.
Before adoption, pin the selected source/version, supported functions,
compiler/features, runtime dependencies and licences; reproduce the relevant
reference claims at that exact scope.

<!-- markdownlint-disable MD013 -->
| Foundation area | Existing candidates | Qualification focus |
| --- | --- | --- |
| Genomic formats | [noodles][oc-noodles], [rust-htslib][oc-htslib] | Native code versus C HTSlib binding; exact format scope. |
| Sequence streaming | [needletail][oc-needletail], Rust-Bio | Parsing, compression and sequence identity. |
| Sequence algorithms | [Rust-Bio][oc-bio] | Selected algorithm semantics; not every complete aligner/caller. |
| Mass-spectrometry data | [mzdata][oc-mzdata], mzpeaks | Supported formats and optional native dependencies. |
| Tables and interchange | [Parquet/Arrow][oc-parquet], Polars | Axes, schema, nulls and round trips. |
| Metadata serialization | [Serde][oc-serde] | Scientific meaning remains a separate contract. |
| Dense algebra | [faer][oc-faer], [ndarray][oc-ndarray], nalgebra | Rank, conditioning, pivoting and numerical backend. |
| Sparse algebra | [sprs][oc-sprs], faer | Layout, solver scope and sparsity preservation. |
| Probability and sampling | [statrs][oc-statrs], [rand_distr][oc-rand] | Parameterization, extreme tails and reproducible draws. |
| Optimisation | [argmin][oc-argmin] | Objective, constraints, convergence and failure. |
| Graphs and neighbours | [petgraph][oc-petgraph], [hnsw_rs][oc-hnsw], [kiddo][oc-kiddo] | Approximation and dimensionality; kiddo targets low-dimensional work. |
| Parallel computation | [Rayon][oc-rayon] | Ordering, reduction semantics and thread budgets. |
| R/Python bridges | [extendr][oc-extendr], [PyO3][oc-pyo3] | Conversion/runtime contracts; no automatic transfer of validation. |
<!-- markdownlint-enable MD013 -->

<!-- markdownlint-disable MD013 -->
| Method area | Representative candidates | Availability boundary |
| --- | --- | --- |
| Regression and regularisation | [Linfa][oc-linfa], SmartCore | Representative methods; not every omics likelihood. |
| Dimension reduction, clustering and classical ML | Linfa, SmartCore | Representative methods. |
| Neural/differentiable machinery | [Burn][oc-burn], [Candle][oc-candle] | Infrastructure; a specific omics model/weights needs qualification. |
| Normalization and transforms | [edge-rs][oc-edge], [rsdeseq2][oc-rsdeseq2], [rust_deseq2][oc-rust-deseq2], selected bixverse modules | Representative method-specific implementations. |
| Differential analysis and empirical Bayes | Existing owner [limma-rust][oc-owner-limma], edge-rs, rsdeseq2, rust_deseq2 and separate [sinmojito implementation][oc-other-limma] | Representative implementations with different contracts and evidence. |
| Mixed/hierarchical models | [epistat-mixed][oc-mixed], edge-rs NEBULA | Restricted; epistat-mixed documents one grouping factor. |
| Mapping and single-cell quantification | [piscem-rs][oc-piscem], [alevin-fry][oc-alevin] | Representative specialist methods. |
| Variant inference | [Varlociraptor][oc-varlociraptor] | Representative specialist inference with scenario-specific evaluation. |
| Single-cell chromatin | [SnapATAC2][oc-snap], selected bixverse components | Representative methods; SnapATAC2 uses Python and Rust. |
| Proteomics identification/quantification | [Sage][oc-sage] | Specialist application; not all protein-level statistical analysis. |
| Mass-spectrum processing | [mzsignal][oc-mzsignal], mzpeaks, mzdata | Representative low-level methods; no complete XCMS-equivalence claim. |
| Gene-set enrichment | [webgestalt_lib][oc-webgestalt], [GSEApy][oc-gseapy], bixverse | Representative methods; preserve each null and universe. |
| Methylation suites and probe-aware analysis | Existing meth-* crates | Scoped components; no full independently qualified minfi/SeSAMe/missMethyl replacement established by this survey. |
| General multi-omics integration | Linfa components, bixverse multimodal modules, neural frameworks | Components/specialised scope; no complete qualified MOFA+ replacement established here. |
<!-- markdownlint-enable MD013 -->

Evaluate [bixverse-rs][oc-bixverse] before proposing another broad facade: it
already exposes separately reusable crates and uses edge-rs for differential
expression. Assess only functions required by the selected consumer, including
optional HDF5, compression, GPU and platform dependencies. Breadth and upstream
test claims do not establish scientific equivalence.

The owner's MassDynamics-derived limma-core and the sinmojito implementation
are different projects. Keep their source, licences, APIs and reference
evidence distinct; never attach one project's parity claims to the other.
The existing producer pin and frozen observation window above remain unchanged.

### Reuse established validation with scoped evidence

Keep the established implementation and independent reference corpus available
as explicit comparators or necessary backends. Record the backend actually used
in configuration and receipts; do not silently substitute implementations.
Compatibility can reproduce an upstream defect, so independent analytical or
truth-known checks remain necessary for the claim being made.

The following are descriptive evidence categories, deliberately separate from
the E1–E6 proposals and existing experiment/maturity labels. They add no
canonical milestones, automatic gates or completed status.

<!-- markdownlint-disable MD013 -->
| Evidence category | Evidence to reuse or obtain for a selected claim |
| --- | --- |
| Source and method identity | Exact implementation, scientific procedure, options, source/licence and dependency scope. |
| Computational correctness | Analytical cases, independent values, invariants, conditioning and boundary/error behavior. |
| Reference compatibility | Pinned independent reference generation and complete intermediate/final comparisons under predeclared tolerances. |
| Statistical calibration | Truth-known designs addressing bias, interval coverage, type-I error/FDR, power and relevant robustness. |
| Assay and recipe qualification | Reference materials/benchmarks, correct identities/annotations and the complete measurement-to-result composition. |
| Intended-use evidence | Held-out cohorts/platforms and applicable scientific/operational evidence for the precise proposed use. |
<!-- markdownlint-enable MD013 -->

Reuse evidence where its method, source, design and input domain match. Resolve
defined gaps rather than repeating every historical experiment. Record support
as method + implementation revision + input domain + design + options +
reference revisions + numerical platform + evidence.

For differential analysis compare retained features, normalization factors,
coefficients, standard errors, degrees of freedom, dispersion/variance,
shrinkage, weights, outliers, statistics, raw/adjusted probabilities and
estimability/failure states. Keep exact categorical decisions where specified
and the original quantity-specific continuous tolerances. Tail comparisons
need explicit underflow treatment. Correlation or overlap of significant hits
alone cannot establish compatibility.

Retain discrepancies and determine their cause: alignment, defaults,
approximation, implementation defect, reference defect or intentional method
change. Never replace independent expected outputs with candidate-generated
values. A changed scientific procedure needs a distinct method version and
appropriate evidence.

Validation does not automatically compose. Correct modules can still normalize
twice, treat cells as donors, discard coverage denominators, choose the wrong
enrichment background or leak test data into fitting. Qualify each admitted
recipe and its supported options. Link affected component/reference versions
to their consuming recipes using existing provenance; recheck the affected
scope after a change without launching unrelated analyses.

### Nextflow and existing workflow ownership

Reuse [the existing Nextflow boundary][oc-nextflow] and
[WP-T00-NEXTFLOW-01][oc-nextflow-package].
The Nextflow receipt covers two existing synthetic Silver commands and their
direct-command comparisons on a standard GitHub Actions runner. It establishes
no production migration, durable resume or scientific admission. Separately,
the canonical registry now records `T00.modular_workflows` complete for its
received reusable-workflow architecture. Reuse that completed scope; a new
consumer still needs its own method and execution qualification.

The numerical/assay libraries remain independent of Nextflow channels,
process state and executors. Use stable command-line and file/manifest
interfaces. [Nextflow processes][oc-nf-process] and [modules][oc-nf-modules]
can invoke Rust and established external engines without a JVM binding.

- The method owns semantic checks, options, numerical behavior, diagnostics,
  complete output and declared partition/global-statistic requirements.
- The workflow owns declared input staging, explicit identity joins, task
  order, resource allocation, bounded concurrency, appropriate retries,
  collection and run-level receipts. A retry cannot repair invalid data.
- Declare reference files and all scientifically material options. Bind
  content identities, seeds, environment and thread budgets. Ensure the
  executable's threading respects the workflow allocation.
- Keep durable scientific receipts separate from
  [Nextflow task-cache/resume state][oc-nf-cache]. A cache hit is neither
  scientific qualification nor a substitute for retained source-bound results.
- Reuse the current GitHub Actions route and the qualified local executor
  within its documented scope. A job launched from Actions does not satisfy
  hosted-only policy if the computation is silently delegated elsewhere.
  [nf-core module tests][oc-nf-tests] check execution contracts; they do not
  independently validate a statistical method.

No new workflow engine, scheduler, publisher or Nextflow migration is a
prerequisite for the current T06/T07 consumers. Extend an adapter only when a
named admitted workload demonstrates a missing execution capability.

### Bounded implementation sequence and owner mapping

**Reconciled 27 December 2026, Australia/Brisbane**, against integration base
`8b0a395665fb1570ac08abc5fe0e59900b9c7a6a`. This is the current routing
decision for the existing Rust programme. E1–E6 identify candidate changes;
the 13 foundational and 14 method areas identify discovery coverage. Neither
defines another implementation queue or a set of approved dependencies.

#### Reading order and source of authority

1. The current scientific consumer and frozen method contract determine the
   need. The [capability crosswalk][rust-crosswalk] identifies the existing
   owner and first useful reuse boundary.
2. [Canonical dependencies][rust-state] and exact source/input/run receipts
   determine readiness. The scoped T07 milestones and
   `T00.modular_workflows` are complete at this snapshot. The active
   performance/Rust package and `A05.advanced_verification` /
   `A07.operational_maturity` retain their unresolved scopes. A completed
   native route is not evidence for every optional Rust replacement.
3. This plan's P01–P12 work units provide the execution and qualification
   framework. Apply the stages affected by the selected change; do not restart
   every stage or treat every historical unchecked box as missing work.
4. The [migration programme][migration], [original port roadmap][rust-roadmap],
   [candidate audit][rust-audit], [workspace design][rust-workspace-design]
   and [language policy][rust-language] retain their method requirements,
   alternatives and dated evidence. Their old inventory or pending statements
   do not override newer source and receiving records. Read the actual Cargo
   manifests before treating an illustrative crate layout as implemented.

This resolves the apparent conflict between older descriptions of QC,
enrichment or references as planned/pending and their later bounded receiving.
Keep the earlier observations and failures; do not rewrite them as if the
later implementation had existed at the time. The current source inventory
above and its receipts identify what can be reused. The five existing
numerical crates and separate catalogue are not a six-crate backlog.

Ponytail selection follows the actual need: retain a suitable existing
function/backend, make the smallest useful change, reuse a suitable upstream
component, or add a bounded Rust implementation for an unmet requirement.
Apply Rust preference among scientifically suitable choices under the
language policy. Correctness is mandatory; a concrete deployment or
maintenance benefit may justify a change without a speed claim.

#### Proposal-to-programme routing

This table routes work, not status or path reservations. Each implementation
must recheck the current package writers and live PRs before claiming paths.

<!-- markdownlint-disable MD013 -->
| Proposal | Existing work units | Existing owner and activation boundary |
| --- | --- | --- |
| E1: complete-run QC | P07, then applicable P09/P11 if reopened | The E1 demand decision retains the native route and defers a new Rust adapter. T07 reopens only for a named unmet consumer; RD keeps its orchestration implementation. |
| E2: descriptive summaries | P01; relevant P03 measurement; P09/P11 | The E2 decision retains both frozen Python consumers and defers extraction until a concrete need justifies source/receipt requalification. T06 keeps study semantics; T07 receives any warranted shared boundary. P06 applies only to a performance claim. |
| E3: measurement contracts | P01 and the selected consumer's P09/P11 | T07 retains types, I/O and method exchange; T08 retains catalogue/Silver schemas. A local checked type or existing file contract may suffice. |
| E4: enrichment coverage | P08–P11 within their applicable scope | T07/meth-enrichment continues its existing mapping, bias, tails and family work. New platforms, regions or methods require a selected consumer and explicit scope. |
| E5: specialist methods | P12 trigger, then P01 for an activated candidate | Existing numerical producers retain their methods. Limma stays with its external owner; T06/T07 retain the selected study/consumer boundary. No new method follows from catalogue availability. |
| E6: workflow and wider methods | Existing T00 workflow lane; relevant P02/P10; P12 for later methods | T00 owns orchestration/Nextflow, T08 catalogue/Silver, T09 trusted publication and repository-standards F04 shared measurement policy. Reuse their received components. |
<!-- markdownlint-enable MD013 -->

The broader omics layers map onto those same responsibilities: measurement
semantics and computational interfaces enter E3 only when needed; assay and
statistical procedures enter their existing E1/E2/E4/E5 owners; recipes retain
their study owners; execution/evidence reuse E6 and P02/P09–P12. A catalogue
row is not an instruction to create a crate, install a backend or run a study.

The older SeSAMe layout's `meth-bayes`, `meth-limma`, `meth-ml`,
`meth-ffi` and `meth-cli` remain design candidates, not missing mandatory
scaffolding. Preserve limma's numerical implementation and separately owned
qualification. Shared algebra candidates such as faer do not authorize
replacing its rank, tail or empirical-Bayes semantics. Assess a selected
function from bixverse/edge-rs or another upstream only when it can meet the
actual missing contract; do not adopt a broad facade by default.

#### Immediate order and next bounded decision

Continue ready, unresolved work already admitted to the existing T07 package.
Use its receipts to distinguish supported-domain, full-consumer, release,
update/rollback and observation gaps from code already implemented. Preserve
the frozen limma observation window; a new document or synthetic rerun earns
no observation day, genuine update cycle or scientific acceptance.

The E1 demand decision above has now concluded **retain the native route;
defer a new Rust adapter**. Preserve that assessment and its reopening
criteria; do not schedule it again as unassessed work. Its documentation
receiving is separate from implementation or scientific acceptance.

**The E2 assessment above now concludes retain the two frozen Python
consumers; defer extraction until its reopening criteria are met.** It
preserves the earlier helper counterproposal and records why the complete
source/receipt qualification cost changes the present decision. Do not
schedule E2 again as unassessed work or count it as an implemented helper.

E3 is a dependency only where the selected increment exposes a real contract
gap. Check [the Silver publication receipt][rust-silver-receipt] before
designing an expression or pharmacogenomic adapter: the VenomSeq raw-count
and CPIC reference routes already have separate `published_verified` receipts,
including immutable Hub revisions and complete remote checks. Reuse those
T08/T09 routes. Their recorded `scientific_admission` and
`participant_measurements` remain false. Publication does not supply an
expression model, observed participant genotypes, clinical linkage or an N1
freeze. E4 continues its existing programme where it completes current scope;
wider enrichment, E5 and broad E6 methods stay conditional.

The next bounded action is to continue a ready, unresolved increment within
the existing P01–P12 programme. E3 activates only for a named measurement
contract gap; its current Silver routes must be inspected first. E1 and E2
retain their completed assessments and explicit reopening triggers. Select
implementation paths only after checking ownership and the actual supported
scope, and keep independent references independent.

This order does not make an independent T06 improvement wait for every
optional T07 maturity task, and no optional port delays an already qualified
scientific route. A decision to add no Rust code is valid. Clinical/source
admission, full families, tolerances, rollback and scientific N0/N1 remain
with their existing owners. This reconciliation changes no dependency status,
backend default, licence boundary or runtime implementation.

[rust-crosswalk]: ../../capability-crosswalk.md
[rust-state]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/conductor/dependencies.json
[rust-roadmap]: ../../../research/rust-port-roadmap.md
[rust-audit]: ../../../research/rust-candidate-audit.md
[rust-workspace-design]: ../../../research/contracts/sesame-rs-workspace.md
[rust-language]: ../../../research/language-dependency-triage.md
[rust-expression]: ../../../scripts/expression_silver.py
[rust-cpic]: ../../../scripts/cpic_silver.py
[rust-silver-schema]: ../../../research/registries/silver-layer-schemas.json
[rust-silver-receipt]: https://github.com/edithatogo/rare-venomics/blob/8b0a395665fb1570ac08abc5fe0e59900b9c7a6a/research/qualification/silver-multimodality-2026-12-26/publication-receiving-2026-12-26.json

### Sources for the reusable-components brief

These sources support the discovery inventory and interface recommendations.
They do not constitute receiving evidence for a selected dependency.

[oc-noodles]: https://docs.rs/noodles/latest/noodles/
[oc-htslib]: https://github.com/rust-bio/rust-htslib
[oc-needletail]: https://docs.rs/needletail/latest/needletail/
[oc-bio]: https://docs.rs/bio/latest/bio/
[oc-mzdata]: https://docs.rs/mzdata/latest/mzdata/
[oc-parquet]: https://docs.rs/parquet/latest/parquet/
[oc-serde]: https://serde.rs/
[oc-faer]: https://docs.rs/faer/latest/faer/
[oc-ndarray]: https://docs.rs/ndarray/latest/ndarray/
[oc-sprs]: https://docs.rs/sprs/latest/sprs/
[oc-statrs]: https://docs.rs/statrs/latest/statrs/
[oc-rand]: https://docs.rs/rand_distr/latest/rand_distr/
[oc-argmin]: https://docs.rs/argmin/latest/argmin/
[oc-petgraph]: https://docs.rs/petgraph/latest/petgraph/
[oc-hnsw]: https://docs.rs/hnsw_rs/latest/hnsw_rs/
[oc-kiddo]: https://docs.rs/crate/kiddo/latest
[oc-rayon]: https://docs.rs/rayon/latest/rayon/
[oc-extendr]: https://extendr.rs/introduction/
[oc-pyo3]: https://github.com/PyO3/pyo3
[oc-linfa]: https://docs.rs/linfa/latest/linfa/
[oc-burn]: https://burn.dev/docs/burn/
[oc-candle]: https://github.com/huggingface/candle
[oc-edge]: https://docs.rs/edge-rs/latest/edge_rs/
[oc-rsdeseq2]: https://github.com/deminden/rsdeseq2
[oc-rust-deseq2]: https://github.com/necoli1822/rust_deseq2
[oc-owner-limma]: https://github.com/edithatogo/limma-rust
[oc-other-limma]: https://docs.rs/limma-rust/latest/limma/
[oc-mixed]: https://docs.rs/epistat-mixed/latest/epistat_mixed/
[oc-piscem]: https://github.com/COMBINE-lab/piscem-rs
[oc-alevin]: https://www.nature.com/articles/s41592-022-01408-3
[oc-varlociraptor]: https://link.springer.com/article/10.1186/s13059-020-01993-6
[oc-snap]: https://snapatac2.scverse.org/
[oc-sage]: https://pubs.acs.org/doi/abs/10.1021/acs.jproteome.3c00486
[oc-mzsignal]: https://docs.rs/mzsignal/latest/mzsignal/
[oc-webgestalt]: https://docs.rs/webgestalt_lib/latest/webgestalt_lib/
[oc-gseapy]: https://academic.oup.com/bioinformatics/article/39/1/btac757/6847088
[oc-bixverse]: https://docs.rs/bixverse-rs/latest/bixverse_rs/
[oc-nextflow]: ../../../tools/nextflow/README.md
[oc-nextflow-package]: ../../work-packages/WP-T00-NEXTFLOW-01.json
[oc-nf-process]: https://docs.seqera.io/nextflow/process
[oc-nf-modules]: https://docs.seqera.io/nextflow/modules
[oc-nf-cache]: https://docs.seqera.io/nextflow/cache-and-resume
[oc-nf-tests]: https://nf-co.re/docs/specifications/components/modules/testing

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

The [receiving ledger][received-t07] bounds each completed item below.
The first three increments support P02, the P04 retained fixture repairs,
P07 arithmetic for the specified HM450 transport, the P09 compiler matrix
and the two P10 consumers. The [technical receipt][p05-received]
covers P05 on the three public pairs with a shared R background.
P07 retains wider corpus and caller profile work. P08
retains statistical falsification and all original native residuals.
P10's two consumers establish execution only. The observed schedule cannot
establish six comparable runners. P12 distinguishes an evaluator rehearsal
from a general runtime change or a completed observation period.

### P01 — Freeze the actual workload and evidence

- [x] Recheck current main, open PRs, package reservations and existing
  upstream implementations. Identify concrete runtime callers, not just
  library imports or an old roadmap entry.
- [x] Freeze the [synthetic detection workload][detection-profile] and
  check all 43 scratch files on invented fixtures. Verify both dependency
  locks and the installed executables around the existing comparison.
  The PR and main runs must supply their own observations.
- [x] Freeze the [EN07 synthetic workload][verified-uploads] at the PR #524
  tree. Verify the source, lock, seed, thread settings, batch inputs and
  full output inventory. Both events matched on 200 batch file positions
  and 27 of 30 derived files. The [three differences][hosted-resources]
  recorded run identities and checksums. Keep one inconclusive experiment.
- [x] Freeze the [foundation fixtures][verified-uploads] on that tree.
  Recheck 44 selected files. Rebuild the eligible and mapping
  inputs, verify the saved comparisons and reproduce the statistical
  receipt. Retain all five [run-specific differences][hosted-resources],
  the expected mapping difference and every held family member.
- [ ] Create source/lock/input/oracle manifests for the remaining workloads
  with exact identities, supported options, sizes, seeds, thread budgets
  and expected full outputs.
- [x] Reconcile the [job clocks and uploads][hosted-resources] for the
  three profiled workflows at PR #524. Record unavailable counters and
  preserve the original SeSAMe comparisons and both limma failure histories
  as regression inputs. The 38 jobs provide no qualifying days.
- [x] Predeclare time, RAM, disk, stored artifact limits, retention and
  stopping rules for future diagnostics on those nine job definitions.
  Use free standard public hosted execution only.
- [x] Receive [the PR 545 observations][usage-receipts] for all nine
  hosted definitions. Keep the failed download and its retry separate.
  The observer starts after checkout. Report every gap and preserve the
  original budgets.
- [ ] Measure the missing whole-job resources before accepting a workload
  increase. Review changed definitions, other lanes and external producer
  budgets separately.

Exit: reviewed frozen workload and resource protocol; no benchmark claim.

### P02 — Receive the reusable central measurement contract

- [x] Use existing F04 paired evaluation and research evidence components.
  Map actual native/Python/R outputs and add only a missing bounded adapter.
- [x] Verify [diagnostic resource accounting][resource-scope] for the
  Python process and serial command runner. Retain the waited-child
  boundary and check the original failure and output identities.
- [x] Verify the [technical replay measurements][technical-processes]
  on PR 546 and main. Retain the observed schema, background selection,
  PID scope, missing profiler coverage and rejected records.
- [ ] Qualify input validation, units, process scope, parent/child identity,
  provenance and rejected stale/partial/malformed evidence for the other
  workloads before accepting their measurements.
- [x] Keep common code in repository-standards; retain local method workloads.
  Reference its exact reviewed revision and receiving evidence before adoption.

Exit: centrally received capability or an explicit source/receiving hold.
Do not copy the shared engine into a second independent implementation.

### P03 — Profile and establish uninstrumented baselines

- [x] Reconcile all [synthetic detection records][detection-profile] from
  runs 50599410143 and 52051986268. Match the two source trees, six file
  identities, command, wall time, peak RSS and exit status. Preserve four
  warmups per job. Keep readings below display resolution in the family.
- [x] Receive the [fresh PR and main logs][fresh-detection-logs] from
  PR #524. Each run supplied all 16 timing records, including four warmups.
  The two checks also verified 43 workload files and 36 output comparisons
  per run. Neither run establishes a speedup or earns an observation day.
- [x] Record the [named view intervals][view-receiver] in the synthetic
  mapping comparison. Check the three policies separately and keep
  the expected difference for a missing first measurement.
- [x] Separate the [whole-family fit][timed-scale] and external checks
  for each invented study. Preserve the complete primary and sensitivity
  families and distinguish R process CPU time from elapsed time.
- [ ] Add stage spans for parse, join, Q/C/D/P/B, views, QC, fit and export.
  Profile native subprocesses directly and record collection coverage.
- [ ] Run separate diagnostic profiles and uninstrumented paired repetitions.
  Keep cold/setup/network/build and warm-compute questions distinct.
- [x] Exercise [six diagnostic controls][diagnostic-controls] on the
  synthetic workloads. The unchanged receipt matched, the delayed control
  exceeded budget in all 103 usable cases, and the heap decision rejected
  three individual increases. The readers rejected incorrect outputs,
  skipped work and incomplete observations. These checks confer no timing
  acceptance, independent runner block or qualifying day.
- [ ] Calibrate variance and consumer-specific budgets. Preserve every raw
  observation and distinguish repeats from independent matched runner blocks.

Exit: reproducible baseline and sensitivity/noise report; initially advisory.

[detection-profile]: ../../../research/qualification/t07-detection-profiles-2026-12-27/README.md

### P04 — Repair SeSAMe numerical and masking semantics

- [x] Execute SR-01/SR-02: pinned reference contract and independent stage-fed
  fixtures, including raw/Q/QC preservation and full metadata/control lineage.
- [x] Execute SR-03: complete D mapping, tie/extrapolation, RGdistort masking,
  derived-beta floors and every QC reader of these masks.
- [x] Execute SR-04/SR-05: shared background/control pools, P sparse semantics,
  B robust estimation and separately qualified normal-exp tail arithmetic.
- [x] Execute SR-06: independent C address-lookup repair and new reference pin,
  preserving the original failed comparison and direct R/Rust diagnostic.

Exit: each supported component matches the independently frozen contract.
A partial dye correction, tolerance change or discarded mismatch is not done.

### P05 — Receive complete SeSAMe method parity

- [x] Execute SR-07 on the six retained stages, both complete EPIC platforms
  and all three implementation pairs without dropping any field or probe.
- [x] Complete SR-07 for the separate [HM450 pair][p05-received].
  Retain all 486,427 probe rows, three comparisons and six stages.
- [x] Require exact masks, missingness, IDs/channels and threshold decisions;
  apply original continuous tolerances and retain all residuals.
- [x] Complete SR-08 for these [three technical pairs][p05-received].
  Verify independent review, the installed hook, all protected checks
  and the source and outputs on main. Keep the R background shared.
- [x] Record supported options/platforms explicitly. Update only accepted
  optional Rust scope; native qualification and cohort admission stay distinct.

[p05-received]: #receiving-the-three-public-technical-pairs

Exit: complete bounded method acceptance or an enumerated remaining hold.
No automatic producer/default-method switch follows.

### P06 — Optimise only measured hotspots

- [x] Verify the measured detection transport change against the frozen
  baseline. Both synthetic runs report 36 successful output comparisons.
  Replaying both heap profiles confirms the lower allocation counts and
  bytes at global peak. Keep the two libc versions separate.
- [x] Rank the [public technical receiver][receiver-diag] on both PR #524
  profiles. Keep all 180 numeric summaries and 36 table identities. Match
  all 80 invented outputs after avoiding redundant arithmetic on equal
  values. All four blocks were unstable. Keep performance unqualified.
- [x] Receive [both PR 540 comparisons][epic-receipts] against every
  original stage. Each run matched all 36 file identities and 180 field
  summaries. Retain earlier failures and unstable timing blocks. The
  instrumented comparison cannot establish whole-job performance.
- [x] Rank [the nine hosted definitions][cost-rank] on six events.
  Compare the existing layout, thread limits, setup costs, repeated
  output and combined batch sizes. Keep separate batches, fresh installs
  and the present thread settings.
- [ ] Rank the other workload families before changing their layout,
  dependency set or concurrency.
- [ ] At the limma owner, examine factorisation reuse for identical effective
  designs only if profiling supports it; retain full-family EB/BH and rank.
- [ ] Run one coherent optimisation experiment, complete oracle comparisons,
  then uninstrumented kernel and end-to-end receiving.
- [x] Record the negative batching result. Every [two-batch pairing][cost-rank]
  exceeded the existing artifact budget with the full output contract.
- [ ] Qualify any SIMD, PGO, allocator or parallel reduction change
  separately. Reject ineffective complexity and retain negative results.

Exit: useful measured improvement with uncertainty and preserved semantics,
or a documented decision to retain the simpler implementation.

[receiver-diag]: ../../../research/qualification/resource-counter-scope-2026-12-27/receiver.md

### P07 — Implement P1 numerical QC

- [x] Complete QC-01 and QC-02 for the [singleton HM450 screen][qc-read].
  Verify the caller, licences, pinned MethylAid method, 13 measurements
  and complete intermediate reference comparison on the PR and main.
- [x] Execute QC-03 to QC-05: five metric calculations, complete-locus
  detection, exact equality flags and current serializer contract.
- [x] Replay the [declared QC-06 HM450 corpus][qc-read] in full. Keep
  one original input, its two positions and permutations distinct from
  the ten invented assays. EPIC and EPICv2 remain unsupported here.
- [ ] Require an independent reference before adding another platform
  or extending the corpus. Carry QC-07 and QC-08 performance, shadow and
  maturity work into P09-P12.

Exit: the named QC implementation passes M0-M2 for its declared scope.
P09-P12 complete its later maturity gates. A pOOBAH replacement cannot stand
in for MethylAid detection.

### P08 — Implement P1 probe-aware enrichment

- [x] Verify the pinned EN-01 methods, licences and clocks and the
  EN-02 independent intermediates for the [two existing callers][clock-receiving]
  on the synthetic HM450 GO and Reactome exchange.
- [x] Check EN-03 mapping and EN-04 probe weights and odds on the
  [synthetic HM450 exchange][mapping-review]. Retain the flattened
  native annotation, feature and platform limits.
- [x] Check the EN-05 mathematical bounds for all 15,995 supplied
  requests and EN-06 raw and received adjustment for the complete
  GO and Reactome families.
- [x] [Explain the 120 finest native discrepancies](#why-120-native-probabilities-missed-tolerance)
  on the fixed fixture. Keep the original tails and failure record.
  Retain the native method. Any proposed replacement still needs
  separate qualification, as do other domains, platforms and custom sets.
- [x] Execute the prespecified EN-07 simulation and frozen comparisons.
  The [single experiment][en-limit] remains inconclusive. Retain the
  native reference and carry EN-08 performance, downstream shadow and
  operational qualification into P09-P12.

Exit: the selected enrichment implementation passes M0-M2 and its initial
statistical falsification. P09-P12 complete later maturity gates. Retain raw
upstream probabilities and the narrowly qualified zero-count receiver; no
blanket clipping or alternative method disguised as compatibility.

### P09 — Qualify robustness, packaging and portability

- [x] Exercise interrupted and failed writes for both Rust QC fixture
  modes with [invented inputs][qc-output-receipt]. Check every output
  byte, destination visibility and recovery on a fresh invocation.

- [x] Exercise [24 selected numerical changes](#test-numerical-decisions-at-their-exact-boundaries)
  across the five Rust packages. Preserve the original misses and verify
  the new cutoff tests against each affected comparison separately.
- [x] [Check both urn endpoints](#enforce-the-draw-limit-at-both-exact-endpoints)
  against the draw limit. Exercise the transition budget, complete
  ordered families and a two-axis missingness example.
- [x] Check [three sources per target](#check-the-first-source-within-each-target)
  under all three projection rules. Verify all 64 invented status
  combinations. Keep the two earlier misses and require both to fail
  on the contributor count in the extended test.
- [ ] Apply the migration plan's fault-oriented matrix: properties,
  differential tests, shrunk fuzz cases, targeted mutation and resource limits.
- [x] Reuse current format/Clippy/coverage/dependency/docs gates; test supported
  feature combinations, MSRV/current compiler and no-default-features.
- [x] Verify [the Linux compiler and feature matrix][rust-six] on
  x86-64 and Arm64, including the three QC recovery tests. Account
  for the separate x86-64 reference and test thread settings.
- [ ] Verify observed resource use, reproducible numerical output and
  error handling for each supported consumer. Document the limits of
  the comparison on each architecture.
- [x] Review names, APIs, licences, features, examples, scientific
  contracts, release metadata and dependency provenance for
  [the five internal Rust packages](#review-the-five-internal-rust-packages).
  Keep distribution and fault testing separate.

Exit: independently reviewed supported-method/feature/platform matrix.
No unsafe/FFI, new crate, runtime or dependency without an actual need.

### P10 — Inherit the central harness

- [x] Receive the central F04 implementation before advancing consumer pins.
  Verify exact source/file digests through the existing adoption mechanism.
- [x] Demonstrate rejection of changed bytes, wrong versions, stale receipts
  and attempted override of local numerical gates on the named synthetic
  QC canary. The [control record][gate-controls] separates seven rejections
  on copies or references to the historical input from the invented cases.
- [x] Execute rare-venomics consumer canary and an independently owned second
  actual consumer before generalising the reusable capability.
- [ ] Feed later upgrades and drift into existing repository-standards
  maintenance, preserving ownership and local workloads.

[gate-controls]: ../../../research/qualification/t07-evaluator-rollback-2026-12-27/gate-controls.json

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

- [x] Freeze the independent consumer window and bounded recurring
  workloads for 20 December through 2 January.
- [ ] Retain failed dates and drift through the final assessment and assess
  regression sensitivity, false alarms, resource drift and artifact retention.
- [x] Perform the real evaluator update and rollback rehearsal on the
  retained A/A input. The changed stage check rejected both invalid controls.
- [x] Receive the [hosted evaluator rehearsal][evaluator-receipt] on
  PR #524 and main. The original, trial and restored evaluators agreed
  on each run's own observations. The PR retained zero of one usable pairs
  and main retained one of one. Both outcomes were inconclusive. Both
  invalid controls failed as expected.
  This adds no qualifying days and changes no production pin.
- [ ] Requalify the affected methods, features and consumers if a broader
  pin change is proposed.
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

The [27 December receiving ledger][received-t07] reconciles these gates
for the named 19 December increments. Checked items apply to the received
fixtures and feature matrix of PRs 424, 427 and 438. Allocation was measured
on the fixed transport fixture. No elapsed-time benefit or standalone
native replacement follows. The ledger also retains cancelled Strict on
PR 443's main commit and the later preservation runs.

[received-t07]: ../../../research/qualification/t07-evaluator-rollback-2026-12-27/README.md

- [x] Full current-base installed-hook, Strict, numerical and privacy checks.
- [x] Full native QC and enrichment families with retained failed attempts.
- [x] Both compiler versions and both architectures, all declared features.
- [x] Actual diagnostic profiles and an independently qualified optimisation.
- [ ] Six independent limma blocks and all fixed harness failure controls.
- [x] Source-bound original artifacts and immutable Hub readback.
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

On 20 December the six inherited repository-standards files on central
main were byte-identical to received revision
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

## 27 December — validate the tracked native-reference companion

Continue `WP-T07-PERFORMANCE-RUST-01` in the compatible
[PR #499](https://github.com/edithatogo/rare-venomics/pull/499) candidate.
Its preservation evidence records the complete 137-member original archive,
twelve later source records, all 23 declared export comparisons and independent
source-specific review. Keep that evidence and its review lineage intact.

The existing preservation tests exercise invented records after loading the
tracked companion. Add one focused regression in the existing
[lifecycle test file][tracked-companion-test] that calls the production
`native_companion` validator on the actual checkout and actual companion bytes.
Use the fixed original source and inventory, independently hash the companion,
and verify the returned companion, NOTICE and seven licence texts byte for byte.
Preserve the existing invented and held-input tests.

This closes a receiving gap between the committed evidence and its existing
production validator. Reuse that validator and the existing P1/Strict lanes;
the superseded standalone source-linkage receiver is not part of the candidate.
The test needs no archive download, publication client or new runtime.

The actual publication, scientific/sample admission, performance acceptance and
production-default flags must remain false. Historical full-database identities
and source dates remain unknown. Passing this contract establishes compatibility
of the retained record; the independent archive and source-specific reviews
still supply their own evidence. Durable preservation remains subject to its
existing exact-plan, approval and immutable-readback boundary.

Independent R05 source review found the focused regression satisfactory.
Hosted execution of the exact candidate, installed-hook replay and
receiving-main verification remain required before this increment is accepted.

[tracked-companion-test]: ../../../tools/hf-release/tests/test_performance_evidence.py

## 27 December — preserve the reviewed native-reference archive

### Receive the attribution and validator prerequisite

[PR499](https://github.com/edithatogo/rare-venomics/pull/499) was received at
`30d4e216f26fe921cfb3d3a82c8d2b5e5ff12517`, tree
`2070041e0025a99349b243751eb82ceefd12e7e9`, on 27 December 2026.
All four changed blobs matched the reviewed candidate, and all 24 concurrent
PR498 Gold blobs remained unchanged. Main
[Strict run52034706529](https://github.com/edithatogo/rare-venomics/actions/runs/52034706529)
passed all 44 checks, including 496 publisher tests and the actual-companion
regression. Main
[P1 run52034706490](https://github.com/edithatogo/rare-venomics/actions/runs/52034706490)
passed all five jobs. The premerge installed native-hook replay passed on the
identical tree. The default publisher receiving run52034706499 passed with
native performance publication skipped.

This accepts the bounded attribution and production-validator increment.
It does not establish archive transfer, full numerical replacement or broader
T07 completion. The native recurrence remains unqualified for replacement;
the retained full-family comparison and all scientific holds remain intact.

### Exact selection and retained history

The owner's instruction to incorporate the recommendations and implement the
first track continues this existing package with the native-preservation batch.
Use branch `archive/t07-native-reference-20261227` and the existing trusted
`hosted-performance` publisher to `edithatogo/rare-omics-atlas`.

Preserve the completed one-canary selection byte for byte in
[the synthetic history][native-synthetic-history]: 1,547 bytes, original Git blob
`3b63566ff9dbc83642f9e02bbf8272a2ea9f120e`, SHA256
`ea8d67892cd404f3781203d5583eab918d5abcc0c070078c8837b120bb696729`.
Its artifact17315891712 and already received publication remain historical.
Keep the older eight-artifact selection and all published synthetic objects.

The active [preservation plan][native-active-plan] selects only original
artifact17315793746 from successful main-push run50502417613, attempt1, at
`54cb5d777e10d3448d691fe15fff978f0874abef`. The original ZIP is 9,739,595 bytes,
SHA256 `240462da13233675eea550b81d35a0b5e8bc80b692e03e0ccc94d44ce019fbd7`.
Its exact 137-member inventory totals 65,955,204 expanded bytes and retains six
named empty diagnostics. The plan's creation time is the producer run's
`2026-12-19T15:03:18Z`, not the later artifact creation time.

The accepted companion remains 169,506 bytes, SHA256
`0cfe22ea7b3d66e2f3d5e90da85bef31bb859aef82a6158621f383d6ff78a014`.
Keep its NOTICE, all seven licence texts, source reviews and historical unknowns
unchanged. The provider expiry observed before this continuation is
3 January 2027 at 01:28:02 Australia/Brisbane.

Root remains the sole integrator. T07/root owns the new exact history path and
the plan document, and T07/lifecycle_gate owns the focused test contribution.
T09/root contributes its already reserved active plan and T07 package record
serially. PR500's shared publisher and T08/T09 package edits remain with their
existing owner; this candidate changes none of those overlapping paths.

### Acceptance for this continuation

1. Bind the existing real-companion regression to the actual active selection.
   Check the selected companion pin against the retained bytes before calling
   the production validator. Preserve all nine material assertions, historical
   unknowns and false action/admission flags. Retain the synthetic assertions
   against the exact historical snapshot and keep all other cases unchanged.
2. Run the complete candidate through current-base hosted Strict verification,
   the actual installed-hook replay, applicable P1 and independent review.
   Receive the exact changed blobs and successful main checks before transfer.
   The adapter, publisher, runtime and workflow require no implementation change.
3. Keep main stable for the existing manual `hosted-performance` execution.
   Its dry run must verify the original provider and unchanged archive plus
   every retained member, then generate the complete 13-object batch.
   Preserve source identity, native bounds and the existing runtime controls.
4. Receive the unchanged ZIP, provider record, separate verification record,
   exact plan, companion, NOTICE and seven licence texts through the existing
   OIDC publisher. Retain no-overwrite and compare-and-swap behavior.
   Require identical dry-run/publication inventories and independently read
   back all 13 objects at the immutable Hub revision.
5. Record the actual publisher source, run, object identities and immutable
   readback outcome in the continuation receipt. A qualified candidate alone
   is not a durable-preservation receipt. Keep the parent package active.

The accepted companion is a fixed prepublication review snapshot:
`publication_performed=false` remains unchanged even after later transfer.
The execution receipt records that subsequent action. Scientific/sample
admission, performance acceptance and default-backend changes remain false.
Native-envelope validation stays explicitly not applicable and
`measurement_complete=false`; no historical full-database identity is inferred.

[native-synthetic-history]: ../../../research/experiments/performance-evidence-history/2026-12-27-synthetic-canary.json
[native-active-plan]: ../../../research/experiments/performance-evidence.json

## 27 December — independent finite-null calibration

### Defect and bounded correction

At inspected main `444a1a1a0ef3c52787e350ed93b3db7f1516e482`, the existing
small-urn calibration test inferred its null masses from adjacent candidate
tail probabilities. A monotone candidate therefore supplied the distribution
against which it was assessed. This was not independent calibration evidence,
even though the separate sequence-enumeration comparison was independent.

Continue the existing package on
`impl/t07-enrichment-falsification-20261227`. In the existing Rust
qualification test, obtain null masses from the independent ordered-draw
enumeration. Apply the candidate's rejection rule to that separate distribution,
retaining all five original odds, five alpha values and the 1e-12 tolerance.
The shared test helper checks the complete matched axes.

An analytic 4-red/4-white/4-draw control supplies masses
`[1, 16, 36, 16, 1] / 70`. Deliberately wrong monotone tails
`[1, 0.001, 0.001, 0.001, 0.001]` must show rejection probability 69/70
at alpha 0.05. This directly checks that an incorrect monotone result can fail
the repaired gate. The crate README states this finite scope and retains the
larger probe-number, multi-gene and end-to-end statistical calibration holds.

The correction changes no production numerical method, native fixture, backend,
tolerance, dependency or workflow. Existing Cargo workspace tests, P1 compiler
and architecture cells, full Strict verification, independent review, actual
installed-hook replay and receiving-main checks qualify the exact candidate.
A source edit alone is not a passing execution receipt. The separate known-truth
extension below adds a bounded workflow mode without changing the production
numerical method.

### Ownership and retained decisions

Root integrates the T07/tail_gate test and README contribution, the T07/root
plan and the T09/root package metadata serially. The exact qualification-test
path was unreserved across the 107 inspected work-package records and is now
reserved to tail_gate. Other writer reservations and the separate active
intake candidates remain unchanged. This explicit cross-owner integration is
not a claim of single-package coverage by the context checker.

Central producer `94fc9496757c356bb6a8d1cd2036b7bae0939327` adds pyperf,
stage-coverage and environment-comparability APIs. The current consumer calls
the unchanged measurement/evaluation API and reports one inconclusive A/A
block, without stage telemetry or verified hardware equivalence. Independent
review found no present caller gap that requires those additions. Retain the
received `613422dc046d858c39866e61bea6dcab67ebdd7f` pin and its fallback;
a version-only rerun does not satisfy the genuine update/rollback criterion.
E1 and E2 retain their completed retain/defer decisions.

All canonical milestone states, original residuals and scientific/sample,
performance and production-default holds remain unchanged. Broader P01-P12
completion still requires its actual evidence, including a justified update
and eligible dated observations.

### Observation prerequisite found during this continuation

The [frozen limma contract][t07-window-contract] requires the earliest scheduled
run, including failure, as its source anchor. It retains all failed dates and
requires a new prospective window after source, runtime or protocol changes.

The 27 December inspection found seven original scheduled attempts for
20-26 December, all on source
`7445a20f8f0bfd8c8c40d488af93c780fd6afcf5`. Three aggregate jobs passed;
four failed. These provider outcomes are not certified qualifying days.
The [20 December aggregate][t07-window-anchor] failed on a provider HTTP403
before the source writes `cohort.json`. Its one-file, 210-byte artifact
17360397405 retains the failure; the missing initial closure is inferred from
that log and the unchanged exception path, not from a fabricated assessment.
The [25 December][t07-window-25] and [26 December][t07-window-26] aggregates
rejected `unqualified_provider_assignment` after each lost a measurement block.

Limma subsequently received transport retry changes on main
`af940bcb0c1716c324f662d7c7f19b85115602ea`. Under the unchanged assessment,
later observations on that source receive `source_revision_drift` against the
original anchor. Preserve every original run and the scheduled final assessment.
Neither waiting until 3 January nor rerunning an old date repairs these holds.
The separate limma owner must receive any new prospective window on its
qualified, frozen source; this T07 correction changes no limma source, schedule,
observation or assessment.

[t07-window-contract]: https://github.com/edithatogo/limma-rust/blob/7445a20f8f0bfd8c8c40d488af93c780fd6afcf5/conductor/tracks/lm02_consumer_20261122/plan.md
[t07-window-anchor]: https://github.com/edithatogo/limma-rust/actions/runs/50607106263/job/156171058253
[t07-window-25]: https://github.com/edithatogo/limma-rust/actions/runs/51770961375/job/160065961143
[t07-window-26]: https://github.com/edithatogo/limma-rust/actions/runs/51931393893/job/160561637307

## 27 December — bounded probe-aware known-truth experiment

### Prospectively fixed question and design

Use the separate `meth_enrichment_known_truth.R --known-truth OUTPUT_DIR`
helper and the existing Rust qualification example's `--known-truth` mode.
The original R exporter remains byte-for-byte unchanged: its 4,000-CpG
GO/Reactome arguments, numerical exports, complete families, historical source
binding and acceptance boundary are preserved. The new experiment records
its own helper/launcher hashes; archived outputs and the PR501 companion remain
unchanged.
The new output directory is separate and contains invented probe relationships,
selected CpGs, native results and complete planned-case dispositions.

Use 128 genes and four layouts: eight private probes per gene; alternating
two/fourteen private probes; and shared-probe counterparts of those two layouts.
Each shared counterpart replaces one private probe per gene with one probe
shared by its consecutive four-gene block. Shared layouts therefore contain
928 distinct probes and 1,024 gene/probe pairs. Equivalent counts are 7.25 in
the balanced shared layout and 1.25/13.25 in the combined layout; the latter
retains raw gene/probe counts of two/fourteen. Native mapping must verify those
identities and denominators. The target genes 1-16 align with complete shared
blocks and have no shared-probe effect spillover.

Choose unambiguous symbols and Entrez IDs deterministically from the pinned
native database before outcomes, then use them to label invented relationships.
Resolve and compare the intended mapping with the original native annotation
flattener. These labels do not make the invented relationships biological
annotations.

Predeclare eleven sets: eight disjoint blocks, a half-overlapping set, and
high/low probe-count strata. Independent uniform CpG scores generate the global
null. For target genes, squaring those scores defines the weak effect and
raising them to the fifth power defines the strong effect. Compare a fixed
0.05 threshold with a fixed top-five-percent selection rule, with deterministic
tie handling. Keep the same underlying draws for declared paired comparisons.

| Cell family | Layout and selection | Planned trials |
| --- | --- | ---: |
| Global null | Each of four layouts, fixed threshold | 4 x 512 |
| Global null | Combined layout, fixed top five percent | 512 |
| Weak and strong effects | Combined layout, each selection rule | 4 x 128 |
| Total | Nine fixed cells | 3,072 |

Every planned trial and each of its eleven set outcomes remains represented:
3,072 cases and 33,792 outcomes. Errors, undefined native results and unrun
budget-limited cases retain explicit statuses. No failed case is dropped,
relabelled as a negative result or retried to improve the statistical outcome.

### Primary inference and separate Rust comparison

The original unmodified `gsameth` is the sole primary statistical method.
There are seven primary endpoints: family rejection risk in the five complete
null cells and target-set power in the two strong-effect cells. Under the
complete null only, any BH rejection is also the family false-discovery event.
Off-target sets in an effect scenario are not asserted to be competitive-null
FDR controls.

Use two-sided exact binomial intervals with tail probability `0.05 / 14`
for each of these seven endpoints, giving a Bonferroni simultaneous family.
The practical null-risk ceiling is 0.075, explicitly 2.5 percentage points above
the nominal 0.05. It is not a claim of exact nominal calibration. The
strong-target power floor is 0.80. Prespecify support, falsification and
inconclusive dispositions from those intervals; incomplete execution prevents
support. Treat unknown outcomes as failures or successes when constructing
worst-case lower/upper bounds. Report weak effects and paired discordances
separately, with pointwise intervals and complete matched denominators.

The Rust native-tail receiver supplies separately assessed concordance of the
full named mapping, numerical intermediates and complete-family outputs.
Its agreement is checked, not assumed. The standalone recurrence remains a
secondary diagnostic with replacement qualification false. Its descriptive
outcomes do not inherit the seven-endpoint primary inference or scientific
admission.

### Execution and receiving

The monolithic mode remains a callable bounded diagnostic. Its two completed
hosted attempts are recorded below. The current P1 workflow uses the disjoint
batch contract to execute the complete fixed experiment instead of repeating
that partial companion on every original-family run.

The monolithic mode can reuse the installed R container after the original
native exchange has been exported. Retain fixed source and package identities
and original native function bodies. A 540-second internal work budget leaves
time to record unrun cases and summaries before the outer 600-second deadline.
The Rust receiver has its own 180-second bound. The standard native job limit
remains 45 minutes; historical runtime is planning evidence, not a guarantee.

Preserve the separate known-truth outputs, execution statuses and both logs.
No new dependency, publisher, runner class, benchmark engine or production
method is introduced. A completed experiment can report falsification or
uncertainty; neither outcome is converted into a method acceptance.
Independent source review, hosted qualification and receiving of the actual
results precede any bounded conclusion.

### PR511 hosted integration repairs

The initial candidate's P1 run52093188792 stopped before the native experiment.
Its preservation tests detected that adding a mode to the original exporter
violated the received historical whole-file binding. The repair restores that
exporter byte for byte and invokes the new helper directly. The publisher,
original digest, archive, companion and preservation tests remain unchanged.
The original failed attempt is retained; no native observations came from it.

The new helper's embedded GPL-2.0-only notice also requires the explicit A04
reviewed-method mapping. The two exact native reference paths are recorded in
REUSE, with controls for missing/changed notices, misleading overrides and
unrelated similarly named files. These three previously unreserved repair paths
are reserved to T07/root; the historical received A04 package is not reopened.

## 27 December — disjoint execution of the fixed known-truth cases

### Observed reason for the execution change

The first completed [native attempt][t07-en07-first] used head
`5f8fbb5310ed70a47dc6077881f28078e6b30860`, tested merge
`55552705a7c5d3ce9ef2c273937866cd8889c13c` and tree
`56c073b1a923ebc98d19594fd016f5270bc58165`. It attempted and computed
687 of the 3,072 planned cases, with zero native receiver failures and
2,385 unrun cases. The primary result was inconclusive.

The [current-base replay][t07-en07-second] used head
`d0ff1244ceeadb9ce103f1975132ed43a8c99dd3`, tested merge
`8eccfea4dd6e41e9a24f4ea060a7824a5f7154a5` and tree
`f6e6bbd2b1927c34d568578a5bd817dcca9ef285`. It attempted and computed
808 cases, again with zero native receiver failures, leaving 2,264 unrun.
Its primary result was also inconclusive. All five P1 jobs, the actual
installed-hook replay, Strict, the four required contexts and SeSAMe parity
passed for that candidate. Patch coverage was 100 percent. These checks
qualify that source only, not the subsequently changed execution mechanism.

The secondary recurrence retained 3,142 native-mismatched terms in the first
attempt and 3,751 in the replay. These aggregates combine numerical-tolerance
and decision mismatches; they are not counts of changed scientific decisions.
Neither attempt qualified standalone replacement. Their exact primary
summaries, source identities, artifact IDs and hashes remain in PR511.

The two attempts reuse the same case identities and random streams. Their
observed counts are never added as independent trials. The remaining work
reflects a bounded execution limit, not an unavailable external dataset.
Complete the already fixed case set through the following execution contract.
The statistical design, sample sizes, endpoints, thresholds, intervals and
interpretation remain unchanged.

### Fixed ownership of native cases

Keep the original `--known-truth OUTPUT_DIR` mode. Add the separate command:

```bash
Rscript --vanilla scripts/tests/meth_enrichment_known_truth.R \
  --known-truth-batch INDEX OUTPUT_DIR
```

The only batch indices are zero through seven. A case belongs to batch
`(replicate - 1) % 8`, preserving each case's original identifier, scenario,
replicate and global stream. Each batch owns 384 cases and 4,224 set outcomes.
Paired selectors share a replicate and therefore remain in the same batch.
Generate the complete original stream table before executing owned cases;
never reseed, renumber or regenerate a case from a batch-local sequence.

Each batch retains the complete global plan, planned set outcomes, stream
table, mappings, sets and interval lookup. Its assigned-case and assigned-result
ledgers identify its exact subset. Dynamic native files contain only owned
cases. Every owned case has an explicit disposition, including native errors,
undefined results and budget-limited nonexecution. Unowned cases do not become
synthetic negative results or a new native status.

### Transport, closure and assembly

Use the same existing native image and install-only reference stage on free
standard hosted runners. Keep the original full-family qualification job and
receiver intact. Native batch jobs can run beside it; gathering requires the
original job's actual successful receiving and the expected batch collection.

Bind each payload and its receipt to the tested source, workflow run and
attempt, batch index, actual helper/assembler source hashes and artifact
identity. A pull-request head and the tested merge source have different roles;
preserve both rather than requiring them to have the same SHA. Use only the
current run's reviewed collection. The collection is a fresh execution of the
fixed experiment and has no input path for earlier partial attempts.

The fixed assembler uses the Python standard library. Require exactly the
eight distinct expected batches and their exact ownership sets. Verify every
manifest, required file and declared counter before assembly. Reconcile native
calls and computed counts against the actual owned statuses; never repair a
declared mismatch silently. Compare all seventeen common scientific and native
files byte for byte across the batches. Verify the original reference anchor's
package subset, R version, native function bodies and database identity;
its separate 4,000-CpG mapping is not the invented experiment's mapping.

Keep every raw batch input immutable. Create a new, explicitly derived exchange
in global canonical order, preserving each selected native row's text. Its
derivation receipt identifies all eight original manifests and artifacts and
the actual assembler source. It is not presented as one original R invocation.
The union must contain all 3,072 distinct planned cases and 33,792 owned set
rows exactly once.

A missing or invalid batch fails collection and leaves an execution hold;
the assembler does not invent missing native rows. Valid `budget_not_run`
records remain in the full planned denominator and are handled by the
unchanged Rust receiver's worst-case bounds and completion veto. Download
action success is insufficient: the pinned action can warn when only some
requested artifact IDs exist, so the assembler independently checks the
complete expected collection.

Each native invocation retains its 540-second soft budget and 600-second
outer deadline, within the standard native job's 45-minute limit. Assembly and
the existing Rust receiver share one 180-second outer bound; the wrapper does
not grant additional Rust time. Transport and compilation have separate
bounded steps within the 20-minute gathering job. Retain all failures. These
resource limits do not change statistical thresholds or authorize a method
promotion.

### Receiving this compatible increment

Keep the execution extension in PR511 and the existing work package. It has
no trusted-main publication, new source-access or main-only prerequisite.
Root receives the disjoint implementation, workflow and documentation
contributions serially, preserving the two completed partial attempts under
their original source identities. The combined candidate requires fresh
current-base installed-hook, Strict, portability, original-family and batch
receiving, independent review and receiving-main verification.

Focused ordinary controls cover exact partition coverage, duplicate and
off-partition cases, changed static/native closure, counter disagreement,
artifact/source/run/attempt mismatch, missing batches, canonical assembly and
preserved missingness. The existing scientific Rust receiver, numerical
tolerance and native reference remain authoritative for their stated scopes.

Complete execution can still report falsification or uncertainty. It does not
supply standalone recurrence qualification, a genuine update/rollback cycle,
prospectively observed maturity, scientific admission or a new production
default. Record later actual results in this PR/CI evidence record and
reconcile their accepted receiving at the next substantive package.

[t07-en07-first]: https://github.com/edithatogo/rare-venomics/actions/runs/52094353898/job/161080301908
[t07-en07-second]: https://github.com/edithatogo/rare-venomics/actions/runs/52097825525/job/161091731278

[evaluator-receipt]: ../../../research/qualification/t07-evaluator-rollback-2026-12-27/receiving.json

[fresh-detection-logs]: ../../../research/qualification/t07-detection-profiles-2026-12-27/receiving.json

[verified-uploads]: ../../../research/qualification/resource-counter-scope-2026-12-27/verified-uploads.json
[hosted-resources]: ../../../research/qualification/resource-counter-scope-2026-12-27/hosted.md
[resource-scope]: ../../../research/qualification/resource-counter-scope-2026-12-27/README.md

[diagnostic-controls]: ../../../research/qualification/resource-counter-scope-2026-12-27/controls.md

### 28 December 2026 — Hosted job counters

The [resource protocol](../../../research/qualification/t07-hosted-job-usage-2026-12-28/protocol.md)
covers 19 jobs across nine existing definitions. Keep the original job
clocks, upload sizes, method checks and every failure. The Linux sampler
adds CPU and block counters, simultaneous memory estimates and observed
storage growth during setup, execution and collection. An unobserved
peak remains possible. Require PR and main evidence before increasing
the workload. Keep P01, performance acceptance and all scientific
decisions open.

Both earlier EN07 receiving ZIPs exceeded 12 MiB. Check the three
lossless table copies before upload. Retain originals on failure and
require all 48 identities. Both local replays fit. Receiving still
needs the protected clocks, counter records and provider byte counts.

## 28 December — separate HM450 technical replay

The [paired comparison](../../../research/qualification/t07-hm450-stages-2026-12-28/README.md)
keeps the two EPIC fixtures in their original invocation. A second invocation
checks the unrelated HM450 pair against independent mask hashes and earlier
missing-value counts. Confirm the complete six stages on the proposed and
receiving trees before deciding SR-07 or SR-08. All sample and rollout
decisions remain separate.

[usage-receipts]: ../../../research/qualification/t07-hm450-stages-2026-12-28/README.md#hosted-baseline-before-the-hm450-check
[epic-receipts]: ../../../research/qualification/t07-hm450-stages-2026-12-28/README.md#epic-baseline-from-pr-540

### QC fixture output after an interrupted write

The earlier E1 review found that a late write failure could leave partial
files at the requested path. Both modes of the existing fixture now write
to a fresh sibling directory and rename it only after every file closes.
The [output checks][qc-output-receipt] used invented inputs. They exercised
the release executable on Linux without reading any research arrays.

The original left partial output in all eight detection and nine array
write failures. At a 641-byte file limit four of the five array files
matched the complete result. The last file was one byte short. With the
repair all 17 failures left the destination absent. A separate SIGXFSZ test
interrupted each mode one byte before the affected file finished. Both
retries matched all original files, two for detection and five for array.
Each retry left the interrupted attempt untouched.

A first repair appended a suffix to the requested name. That failed for
a valid 255-byte name. A short sibling name now passes the same check.
Rust 1.95.0, 1.97.1 and 1.100.1 each passed 27 tests with the IDAT
feature and Clippy on Linux x86-64. Hosted CI uses 1.95.0 and 1.100.1.
The general portability and performance decisions remain open. This
fixture still has one writer in a trusted scratch directory. Concurrent
changes to the directory, deferred errors reported only on close and
crash durability are outside this check.

The independent methods review distinguished the initial five-file
interruption check from the two-file case. A second run then exercised
the missing detection interruption. The assurance review distinguished
the two installed compilers from the hosted matrix. The extra 1.100.1
run supplied local evidence for the remaining compiler.

[qc-output-receipt]: ../../../research/qualification/t07-qc-output-2026-12-28/receipt.json

### Measure the singleton screen in the existing QC comparator

The direct call to `atlas_qc_methylaid` is in `atlas_qc_run` in
`scripts/native_cohort_qc.R`. The Python cohort launcher starts that
driver. The driver writes the five-row screen through `atlas_qc_emit`
before the separate SeSAMe path. The unrelated technical comparator
constructed its own summary without timing that caller. Searching the
tracked R sources found no other direct call. The new diagnostic passes
the same function to a local timer. It never runs the cohort launcher.

Use the [summary contract][screen-summary] and the
[array contract][screen-array] for the licences, R and package versions,
input pair, feature counts, controls, channels, detection denominator and
thresholds. Keep MethylAid 1.44.0 in the separate GPL-2.0-or-later
reference runtime. The Rust package keeps its existing licence and
implementation. This work imports no upstream code. The comparator now
also verifies the frozen source of `summarizeWholeBunch` and compares
its formals and body to the installed function. It preserves the
independent raw signal, control membership, transform, background and
detection checks.

An R 4.5.0 rehearsal with invented values measured all 13 spans. A
missing expected value column initially escaped the numeric comparison.
The driver now checks the reference shape first. Both standalone and
embedded rehearsals rejected ten invalid cases, including repeated,
missing and changed operations. These are implementation checks only.
The [timing field definitions][screen-timing] distinguish each inclusive
parent from its children. The real measurements require the existing
pinned R 4.5.2 hosted comparator on the PR and main. Keep QC-01,
QC-02 and QC-06 open pending their respective evidence. No participant
run, speedup, default change or additional platform is approved.

[screen-summary]: ../../../research/contracts/meth-qc-summary-v1.json
[screen-array]: ../../../research/contracts/meth-qc-array-v1.json
[screen-timing]: ../../../tools/sesame-rs/crates/meth-qc/README.md#native-screen-diagnostics

### Receiving the three public technical pairs

[PR 546][hm-run-pr] and [receiving main][hm-run-main] checked the same
tree. The pull request used `66b25ee034471051095202d097339cff912328fc`.
Protected main received `638ec77aff89df3fd943ccf6877abed382fc191f`.
The tree was `1e43d4309e11e7e7280a6ea5ef689bffcd8fcf8d`.
The installed hook passed on the same tree. Both [PR Strict][hm-ci-pr]
and [main Strict][hm-ci-main] passed all 44 checks. All 13 changed
files matched. The separate [advisory failure][hm-advisory-fail] kept
its request and lexical report. The [retry][hm-advisory-pass] used
the identical request and lexical bytes after an HTTP error.

Each comparison job checked the same eleven pinned R inputs totalling
234,599 bytes. The table records the full job clock, transfer attempts
and provider archive ID. The job limit stayed at 2,100 seconds.

| Event | Run | Seconds | Attempts | Archive |
| --- | --- | --- | --- | --- |
| PR | 52402793886 | 754 | 11 | 18093589460 |
| Main | 52409918293 | 755 | 11 | 18099386508 |

The PR archive has SHA-256
`bf8fbb3bae441b361e38544c664dc0f4a14cdad8f35122e8ec5b8e156be6380a`.
The main archive has SHA-256
`53b4e0275495207e44bb92c9d347db2b8a6ddd5dda75257ed79be18d089df888`.
Both HM450 projections have SHA-256
`71deceed0fc39c5df4d4bfab264daec02f2699d74d6f2b3645eaed61b747ed04`.
To reproduce this digest, read the HM450 receipt in each archive.
Keep the outer HM450 key in the platforms object. For that key keep
only `masks`, `input_sha256`, `background`, `stages`, `r_stage_summary`,
`r_pool_lineage`, `c_stage_status`, `full_families_validated`,
`all_primary_parity_passed`, `r_vs_rust_parity_passed` and
`scientific_admission`. Hash the compact, sorted JSON bytes from
Python with ASCII escapes and no trailing newline.

Across the three platforms, each event returned 54 matching output
identities and 270 numeric summaries. The HM450 fixture accounted for
18 outputs, 90 summaries and 486,427 ordered probes. The three pairs
were C with R, C with Rust and R with Rust. The six stages accounted
for 37,195,956 finite numeric pairs, 6,582,474 jointly missing values
and 17,511,372 channel and mask comparisons on HM450. Both mask hashes
matched the independent reference. Missing beta counts were 2 at raw,
29,506 after Q and 79,947 at QCDPB.

The raw, Q and QC stages matched exactly. Each platform had 14 later
signal summaries with a maximum absolute error above 1e-12. The
maximum relative errors in all 42 summaries stayed below 1e-12.
The HM450 maxima were 3.6380e-12 absolute and 3.5259e-14 relative.
No position failed the frozen absolute-or-relative rule. All IDs,
channels, masks and missingness agreed. Preserve the [original failed
comparisons][hm-history] and the [source retry][hm-baseline].

The independent methods and assurance reviews cover the named fixtures
and protected receipts. Rust used the R-selected background, including
20,342 exclusions and 613 negative-control identifiers for HM450.
Agreement is conditional on that selection. SR-07 and SR-08 cover only
this bounded six-stage comparison. Keep the original automatic parity
flag false. No independent selection, production replacement, private
cohort, scientific result, new platform or speed claim follows.

[hm-run-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793886/job/162095218631
[hm-run-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52409918293/job/162119123443
[hm-ci-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793908
[hm-ci-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52409918292
[hm-advisory-fail]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793973/job/162095218396
[hm-advisory-pass]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793973/job/162096009803
[hm-history]: ../../../research/qualification/t07-sesame-parity-audit-2026-12-15/README.md
[hm-baseline]: ../../../research/qualification/t07-hm450-stages-2026-12-28/README.md#pinned-r-source-recovery

### Process accounting for the three public technical pairs

The [PR job][hm-run-pr] and [main job][hm-run-main] each launched
one process for both EPIC fixtures and another for HM450. Each job
reported 12 serial commands and 18 stage comparisons. Check the source,
run, attempt, profile hash, command order, executable, parent, child and
exit status together. Bind the log digests and stage order to the same
receipt. All 1,294 single edits in the independent readback failed.
These checks covered stale identities, missing records, reordered
commands, counter types, scope labels and incorrect success claims.

The EPIC process spent 480.80 of 631.25 seconds in comparisons on the PR
and 459.19 of 623.47 on main. Its instrumented Python profile retained
256 of 748 functions per run. R sampling covered the two EPIC reference
commands per run. HM450 had direct command and comparison timings only.
The Linux parent and waited-child RSS fields are lifetime maxima in KiB.
Storage bytes include waited-for children. Keep filesystem operations
separate. Preserve the [accounting limits][resource-scope]. These
observations support no throughput estimate, whole-job peak or speedup.

[technical-processes]: #process-accounting-for-the-three-public-technical-pairs

### Separate clocks for the existing enrichment reference

The [EN-01 protocol][en-clock] records exactly which callers and outputs
are in scope. Four hosted profiles already cover the original workload.
The sampled tables omit separate PWF and BH measurements. Add ten
diagnostic clocks only after both original processes pass. Compare both
complete families with their independent EN-02 exchange. Keep all
original and received values and failed attempts. Await both hosted
receipts before crediting these measurements. No performance or method
decision follows from one instrumented execution.

[en-clock]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/protocol.md

### Verify the prespecified confidence limits

The [same protocol][en-clock] records the EN-07 receiving defect, two
full executable counterexamples and the independent interval and outcome
checks. The [receipt][en-limit] binds the original and revised receiver
hashes to the exact archives. The fixed simulation ran to completion.
Its result remains inconclusive. Treat repeated receipts as one fixed
experiment and retain the original native method and all residuals.

Use a fresh directory for each EN-07 exchange. The prior receiver
could truncate two outputs on interruption while leaving an earlier
receipt in place. The [interruption test][en-retry] covers the new
single-writer rule. Keep command status and full output checks separate.

[en-retry]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/protocol.md#interruptions-and-existing-reports
[en-limit]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/known-truth.json

### Recover an unavailable technical input

The [first attempt and transfer checks][en-source] show why the
reference job stopped before the R calculation. Retry only a refused
HTTP 503 open through the existing helper. Retain the exact reference
contracts and all five original content pins. An incomplete attempt
gets no reference credit.

[en-source]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/protocol.md#recover-the-five-public-reference-inputs

### Receive the singleton screen and technical corpus

The [PR run][qc-clock-pr] and [main run][qc-clock-main] for PR 547
returned the same 92 comparison rows, nine invocation outcomes, 41 hash
records and full runtime versions. Both used R 4.5.2, Bioconductor 3.22,
MethylAid 1.44.0 and minfi 1.56.0. The recorded executable length and
digest matched. These are the identities recorded by the two jobs.
The separate [caller and licence review][screen-array] remains in force.

Each invocation of the comparator used the single approved original pair
in two named positions. The original and permuted runs each compared
971,024 detection values with exact passing and missing flags. They also
compared both raw signal channels, all five summary values and flags in
each position, 28 intermediate values and all control assignments. The
denominator is 485,512 loci per position. The ten invented assays added
30,120 detection positions in each order. All 92 checks passed and every
reported maximum error was zero. The singleton replay also checked all
five rows and exact serialization against the unmodified caller.

| Inclusive wall time in seconds | PR | Main |
| --- | ---: | ---: |
| `original` | 3.776 | 3.26 |
| `read.metharray.exp` | 1.373 | 1.341 |
| `replaceZero` | 0.046999999999997 | 0.0380000000000003 |
| `detectionP` | 1.022 | 0.854000000000003 |
| `summarizeControls` | 0.18 | 0.156000000000002 |
| `summarizeMUvalues` | 1.067 | 0.829999999999998 |
| `summarizeWholeBunch` | 3.691 | 3.22 |
| `prepareData` | 0.00100000000000477 | 0.000999999999997669 |
| `updateObject` | 0 | 0 |
| `.arrayType` | 0 | 0 |
| `as.background` | 0.00200000000000244 | 0.00100000000000122 |
| `instrumented` | 3.697 | 3.225 |
| `serialize` | 0 | 0 |

Keep zero readings below clock resolution. The [nested timings][screen-timing]
include their children. Do not sum the rows. Both archives passed the
auxiliary checks against earlier fixtures. The independent reader rejected
416 altered qualification records and 158 malformed timing tables per run.
R04 and R06 reviewed the bounded results. Reuse of the same technical pair
does not provide biological replication. These MethylAid checks confer no
EPIC or EPICv2 qualification, sample decision, speedup or production change.

[qc-read]: #receive-the-singleton-screen-and-technical-corpus
[qc-clock-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007591/job/162146464174
[qc-clock-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172182/job/162170765342

### Receiving the cost ranking

The [ranked observations][cost-rank] cover 112 successful jobs in the
nine hosted definitions over three PR and main pairs. Preserve both
failed transfers. Exclude the first main attempt of the PR 547
performance workflow from the pairs, including its eight batches.
All 168 two-batch combinations exceed the existing per-job upload
limit. Keep the current layout. The setup cost alone provides no
evidence for caching executable content.

[cost-rank]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/protocol.md#time-spent-on-the-eight-known-truth-batches

### Reconcile compiler tests with the separate R reference

Each event ran four jobs on Ubuntu 24.04. Both x86-64 and Arm64
used Rust 1.95.0 and 1.100.1. Cargo build jobs and test threads were
each set to two. These are settings. Actual simultaneous CPU use and
numerical reproducibility between architectures remain open.

| PR | Event | Rust matrix | Separate x86-64 reference |
| ---: | --- | --- | --- |
| 545 | PR | [52385234303][p09-matrix-545-pr] | [52385234613][p09-ref-545-pr] |
| 545 | Main | [52393851600][p09-matrix-545-main] | [52393851486][p09-ref-545-main] |
| 546 | PR | [52402793967][p09-matrix-546-pr] | [52402793886][p09-ref-546-pr] |
| 546 | Main | [52409918332][p09-matrix-546-main] | [52409918293][p09-ref-546-main] |
| 547 | PR | [52418007518][p09-matrix-547-pr] | [52418007558][p09-ref-547-pr] |
| 547 | Main | [52425172198][p09-matrix-547-main] | [52425172126][p09-ref-547-main] |

Each matrix job passed 132 workspace tests with default features,
the same 132 without defaults and 137 with all features. The
enrichment example repeated 11 tests. The array example passed
three additional tests in PRs 545 and 546 and six in PR 547. Its
new cases check a late failure and retry, output naming and refusal
to overwrite existing paths. Distinct passing names per job rose
from 140 to 143. The 9,984 passes include repeats across commands,
compilers, architectures and events.

Each workspace invocation ignored the same test requiring R. Count
none of those 72 skips as passes. The six separate reference jobs
reported identical input and output hashes for the 1,018-row test.
The first download on the PR 545 reference run failed. Only the
second attempt qualified. There is no Arm64 reference result.

The main performance run for PR 547 used [attempt two][matrix-retry].
The earlier four compiler jobs passed, but the reference input
failed before enrichment. Keep all 15 jobs from attempt one outside
these figures.

[matrix-retry]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198/attempts/2

The five local crates still disable publication. Cargo reports
Apache-2.0 for types, I/O and preprocessing, GPL-2.0-or-later for
QC and GPL-2.0-only for enrichment. QC adds the optional I/O and
types dependencies only with the IDAT feature. The same six
external packages and checksums appear in the lock throughout.
This check covers the declared dependency and licence information.
It grants no distribution rights or performance qualification.

[rust-six]: #reconcile-compiler-tests-with-the-separate-r-reference
[p09-matrix-545-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234303
[p09-ref-545-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613
[p09-matrix-545-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52393851600
[p09-ref-545-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52393851486
[p09-matrix-546-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793967
[p09-ref-546-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793886
[p09-matrix-546-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52409918332
[p09-ref-546-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52409918293
[p09-matrix-547-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007518
[p09-ref-547-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007558
[p09-matrix-547-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198
[p09-ref-547-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172126

[mapping-review]: ../../../research/qualification/t07-enrichment-stages-2026-12-28/protocol.md#verify-mapping-bias-and-adjustment-in-the-reference-exchange

### EN-01 and EN-02 on the pinned GO and Reactome calls

[PR #548][en548-pr] and [its receiving run][en548-main] executed the
[two existing callers][en-clock] on the synthetic HM450 exchange.
The [method contract][en548-contract] and [licence record][en548-licence]
continue to apply. Both jobs ran the original methods and the independent
exporter before collecting these R process times in seconds.

| Stage | Items | PR | Main |
| --- | ---: | ---: | ---: |
| `annotation_subset` | 4,000 | 0.042 | 0.061 |
| `flatten` | 4,000 | 2.382 | 3.019 |
| `mapping_inclusive` | 4,000 | 0.697 | 1.056 |
| `pwf` | 2,906 | 0.014 | 0.014 |
| `GO_tail` | 13,817 | 0.322 | 0.435 |
| `GO_raw_BH` | 13,817 | 0.001 | 0.002 |
| `GO_received_BH` | 13,817 | 0.001 | 0.001 |
| `Reactome_tail` | 2,178 | 0.048 | 0.096 |
| `Reactome_raw_BH` | 2,178 | 0.000 | 0.001 |
| `Reactome_received_BH` | 2,178 | 0.001 | 0.000 |

The entries show elapsed time to three decimal places. Retain zero
readings at the observed resolution. The inclusive mapping repeats
work from the earlier calls. Do not sum the rows. The original
provider uploads are 18111457027 and 18117417056. Each contained
155 members including the timing table. Its rows matched the exchange
and the exact profiler source. We checked the five download lines in
each job log against 121,086,183 bytes of pinned inputs. The archive
omits the separate Reactome contract. The five lines alone do not
show whether any open required a retry.

All 36 numerical reference tables matched the earlier receipts.
The 15,995 tests still include every zero-hit term. All adjusted
values were one. The 120 finest native disagreements remain. Across
the four pairs of PR and main runs the same seven derived EN-07
files matched byte for byte. The 99/128 outcome remains inconclusive. Continue
with the original native method.

After #547 and #548 merged, only the second performance run attempt
on protected main qualified for each commit. The first main attempt
after #547 encountered HTTP 503 at the third reference input. The
[first main attempt after #548][en548-stop] reached the five-minute
limit while installing the pinned diagnostic tool.
The 24 files in its partial reference archive precede
the comparison. Exclude all 15 jobs and 31 uploads from this attempt,
including its eight completed batches. The final receiver rejected the
incomplete evidence. Keep each attempt and its original result separate.

The compiler matrix now covers 32 jobs across those eight
events, with 13,392 successful invocations and
96 ignored invocations. Repeated test names represent
configuration coverage. The 145 distinct names and the separate
reference jobs confer no new platform, timing or scientific acceptance.

[clock-receiving]: #en-01-and-en-02-on-the-pinned-go-and-reactome-calls
[en548-stop]: https://github.com/edithatogo/rare-venomics/actions/runs/52446434522/job/162242112797
[en548-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52439733216/job/162219724832
[en548-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52446434522/job/162262242555
[en548-contract]: ../../../research/contracts/meth-enrichment-reference-v1.json
[en548-licence]: ../../../tools/sesame-rs/crates/meth-enrichment/NOTICE.md

### Why 120 native probabilities missed tolerance

The [PR archive][en548-pr] and the [second main attempt][en548-main]
supply the same 15,995 tested requests, original probabilities and
independent interval bounds in the same order. Use the tested rows in
`performance-profiles/decimal-tail-family-bounds.json`. These two checks
repeat one synthetic experiment. The following diagnostic ran separately
on Linux x86-64 with R 4.5.0 and GNU C++ 14.2.0.

The reference is [BiasedUrn 2.0.12][tail-lib] by Agner Fog, GPL-3.0-only.
Build its original C++ sources as a shared library with R headers,
GNU C++17, optimisation level 2, `R_BUILD=1` and `MAXCOLORS=32`. Use
the original univariate R wrapper in a fresh process for each run.
The experiment used temporary copies, without linking to Rust or changing
the installed package. The original `src/wnchyppr.cpp` has SHA-256
`bf0217a4af89c8cd61c661f897eb5977918c2e2f5927e7f49680cc1261589734`.

1. For every request use the recorded binary64 odds, two counts, draw
   count and integer threshold. Evaluate the direct upper tail at that
   threshold minus one with requested precision 1e-16. The original
   library reproduced every hosted value exactly.
2. In a temporary build, record the [univariate log coefficient][tail-site]
   and return its original value. Retain the request ordinal, red and white
   counts, draws, current red hits, both operands and their difference.
   The original and traced output vectors matched byte for byte.
3. Replay the same calls. For red count *r*, white count *w*, draws *d*
   and current red hits *x*, form the exact integer product
   `choose(r, x) * choose(w, d - x)`. Take its natural logarithm using
   Python Decimal at 80 significant digits. Require both adjacent Decimal
   numbers to round to the same binary64 value. Substitute that number
   at this one return point. Leave the rest of the method unchanged.

All 54,603 calls matched in order, arguments and original operands.
An independent sum of log factorials at 170 digits reproduced all the
new coefficients across 21,901 distinct argument tuples. Exact rational
comparison showed that each subtraction already equalled the difference
of its two stored operands. Earlier rounding in the combined coefficient
is sufficient to explain these misses. The test cannot apportion that
error among the earlier operations.

Use the larger distance to either endpoint of the archived interval.
For probabilities in the unit interval the frozen absolute allowance
already covers the relative allowance. Compare at 1e-12 before rounding.

Original and Replay count misses. Smaller and Larger count terms whose
error decreased or increased. The maximum is the largest replay error.

| Family | Tested | Original | Replay | Smaller | Larger | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GO | 13,817 | 117 | 0 | 620 | 22 | 2.046e-13 |
| Reactome | 2,178 | 3 | 0 | 26 | 1 | 6.723e-14 |

The last column rounds up. All 23 increases stayed within tolerance.
No direct probability crossed 0.05. This exploratory diagnosis leaves
the native outputs, including all 120 misses, in place. It supplies no
new evidence for default or summed tails, nontrivial adjusted values,
method replacement, scientific admission or another population.

[tail-lib]: https://github.com/cran/BiasedUrn/tree/b660e2133f612cd5583a4797abfd87c83a8367a4
[tail-site]: https://github.com/cran/BiasedUrn/blob/b660e2133f612cd5583a4797abfd87c83a8367a4/src/wnchyppr.cpp#L518-L540

### Rust stage times on EPIC and EPICv2

The PR #547 command receipts measured the entire Rust child. The
[PR run][stage-before-pr] recorded 3.925045 s on EPIC and 4.371751 s
on EPICv2. The [main run][stage-before-main] recorded 5.661584 s and
6.421724 s. Neither recorded Rust intervals. These four readings come from
two events on the same tree and imply no improvement or regression.

The [existing job][stage-replay] now asks the [Rust adapter][stage-rust]
for cumulative monotonic times on EPIC and EPICv2. The separate HM450 call
keeps its original argument list and empty Rust standard output. No new
source, replicate, runner or job is needed. Keep the existing R sampling,
Python profile, waited-child counters, memory limits, timeouts and output
budgets. Only the two public technical fixtures enter the timed route.

| Interval group | Number | Included work |
| --- | ---: | --- |
| Inputs and pairing | 8 | Ordering, masks, manifest, channels and pair checks |
| Raw assay | 2 | Join ordered signals and configure the assay and background |
| Metadata | 1 | Create the directory and flush the metadata file |
| Transformations | 5 | Q, C, D, P and B in the original order |
| Stage exports | 6 | Raw and each cumulative stage through QCDPB |

The first interval starts just before reading the ordering file. The final
one ends after the last stage writer flushes. The spans include clock
overhead. Process setup, writing the timing table and teardown fall outside
the measured sequence. The outer clock covers opening the logs,
spawning the child and waiting for completion. The caller also records
Linux resource use. Its RSS value is a lifetime
high-water mark across waited children.

Each clock row includes the platform, frozen manifest row count, stage
and cumulative wall nanoseconds. Derive each duration by subtracting
the preceding offset, starting at zero. Retain equal readings. The last
offset must be positive and within the enclosing clock, allowing one
microsecond for rounding. This unit does not establish clock accuracy.

To check an upload, read the two platform entries in
`technical-arrays/receipt.json`. Regenerate the tab-separated lines from
`rust_profile.stages` using the ordered names in the [reader][stage-replay].
Check the byte count and SHA-256 against the Rust command's standard
output. Require exactly 22 lines after the header, one final newline
and at most 2,048 bytes. The timing table contains no probe identifiers or assay
measurements. The original stage files stay in runner scratch.

A clock failure stops that platform and fails the combined replay.
The loop can still collect the next platform. The separate HM450
step requires the combined replay to succeed. An intact clock leaves
all numerical checks mandatory, including the final stage. Verify both
complete families and the separate HM450 control on the PR and main
before accepting these diagnostics. Keep P03 open for views, fit and
independent uninstrumented repetitions. Preserve the current method
and all admission decisions.

[stage-before-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007558
[stage-before-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172126
[stage-replay]: ../../../scripts/tests/replay_technical_array_repair.py
[stage-rust]: ../../../tools/sesame-rs/crates/meth-preprocess/examples/qualify_technical_array.rs

### Review the five internal Rust packages

The [received workspace][scope-workspace] and the technical timing
candidate use five unpublished packages at version 0.1.0. Each declares
Rust 1.95 and edition 2024. The six registry archives matched the
[lockfile][scope-lock]. All 159 regular files in the archives matched
the locally installed copies, including 14 licence files. Only
`crc32fast` had a build script. Its request for the default feature
of `cfg-if` resolves to no named feature.

| Local configuration | Items | Inherent functions | Modules | Examples |
| --- | ---: | ---: | ---: | ---: |
| Default | 111 | 114 | 8 | 5 |
| No default features | 111 | 114 | 8 | 5 |
| Default plus `meth-qc/idat` | 122 | 126 | 9 | 6 |

On x86-64 Linux, use Cargo 1.95.0 offline and locked with a separate
target directory per configuration. Compare `cargo metadata` in format
1 and `cargo tree` with normal, build and feature edges for x86-64
and Arm64 Linux. The resolved trees agreed for each configuration.
The default resolution also matched 32 hosted compiler jobs across
[PRs 545 to 547][rust-six], [PR 548][scope-pr548] and its
[receiving run][scope-main548]. The second target's tree is
a dependency check. Keep hosted execution separate.

Generate the workspace documentation without dependencies. Join
each rustdoc item list to its module sidebars and count the 30
redirects separately. Compare normalized item declarations and
inherent function headings. Exclude trait implementations. Enabling
`idat` adds only the QC array module and its eleven items. Check
the examples with `cargo check --workspace --examples`. Only
`array_fixture` requires that feature. The timing option changes
the technical example. Only two integration test files also changed. All
compared library signatures match.
This checks the documented API and compilation only.

The workspace licence covers types, IO and preprocessing. Preserve
the [SeSAMe adaptation terms][scope-sesame]. The
[QC notice][scope-qc] records GPL-2.0-or-later for the core and the
GPLv3-or-later election with IDAT. The [enrichment notice][scope-en]
records GPL-2.0-only and a separate BiasedUrn process. Enrichment
has no Rust dependencies.

The ten file checks cover the named exchange, EPIC platform,
HM450 raw/Q and stages, both HM450 QC versions, the two MethylAid
contracts, enrichment and performance workloads. Preserve the two QC
versions and the first failure. The native bindings retain MethylAid
and missMethyl 1.44.0 on their own pinned sources. None of these
contracts or the workspace lock changed.

`cargo package --list` on the received workspace reported 65 tracked
files plus 15 generated paths. All five manifests lack documentation,
homepage and repository URLs. The three Apache-2.0 file lists omit the
workspace licence text. Preserve the repository licence with the source
and review links, bundled licences and package contents before any
distribution. No package release, scientific admission, architecture
extension or timing acceptance follows.

[scope-workspace]: https://github.com/edithatogo/rare-venomics/tree/dfcf613371461abc61b9f6b21af5f50b39299308/tools/sesame-rs
[scope-lock]: ../../../tools/sesame-rs/Cargo.lock
[scope-sesame]: ../../../tools/sesame-rs/crates/meth-preprocess/NOTICE
[scope-qc]: ../../../tools/sesame-rs/crates/meth-qc/NOTICE.md
[scope-en]: ../../../tools/sesame-rs/crates/meth-enrichment/NOTICE.md
[scope-pr548]: https://github.com/edithatogo/rare-venomics/actions/runs/52439733216
[scope-main548]: https://github.com/edithatogo/rare-venomics/actions/runs/52446434522/attempts/2

### Test numerical decisions at their exact boundaries

The [original test suites][tie-base] detected 15 of 18 selected changes
to numerical rules. They missed two changes to the false discovery rate
(FDR) comparison and one change to pOOBAH masking. All three original
rules were correct. Two new tests use the existing invented inputs.

- [Enrichment][tie-en] uses three tested terms. For the first rank,
  a raw probability of 0.05 divided by three gives an adjusted value
  of 0.05. Moving that probability up by one representable value moves
  the result just above the cutoff. Compare each result with the reported
  value at 0.05 and its two neighbours. Three pairs agree on the decision
  and retain the original FDR. The other three must fail even though
  they are within numerical tolerance.
- [Preprocessing][tie-p] uses the background probe of the four-probe
  fixture. The larger channel maximum is 130. With the two 1–1,000
  priors the smaller upper tail is 0.87. Only the threshold immediately
  below that probability masks the probe. Equality and the next higher
  threshold both leave the probe available.

#### Repeat the fault checks

Use the workspace at the linked commit with the two added tests. In an
isolated copy, build the following integration test targets with Rust
1.95.0 and the command below.

```sh
cargo test --locked --offline --all-features \
  -p "$PACKAGE" --test "$TARGET" --no-run
```

Run each test binary with one test thread. For each
change below, run the unmodified tests, apply just that change, rebuild
and run again, then restore and repeat. A compilation error, a timeout
or an unrelated test crash is insufficient. Check the named test results
and the restored executable hash in the same build directory.

- `meth-types` (`named_views`, `observed_values`) checked four changes.
  Compare shapes alone, switch matrix order, exclude zero or exclude one.
- `meth-io` (`raw_signals`) checked the effect of holding equal bead
  counts in both channels.
- `meth-preprocess` (`dpb_stages`) checked three changes. Expose masked
  beta or M values, or mask at equality.
- `meth-qc` (`summary`, `detection`) reversed equality for detection,
  control flags and zero scale in three separate builds.
- `meth-enrichment` (`qualification`) checked seven changes. Accept a
  mismatched build, add a term to the BH denominator, use the opposite
  tail, use strict less-than for reported FDR, compare against
  0.0500000000001, replace the raw probability with the received one
  or drop the running minimum.

All 18 changes now fail numerical tests. The bead check and both FDR
changes each altered two comparisons together. An additional six runs
changed those comparisons one at a time. The original suites detected
both bead changes and missed all four FDR changes. The updated suites
detected all six. Each of the 48 comparisons across both test versions
restored the passing tests and executable hash. One altered BH formula
produced a compiler warning and failed two tests.

This was a local Linux x86-64 diagnostic. Each test invocation had a
30-second CPU limit, 60-second elapsed limit and 1 GiB address-space
limit. The limits exclude the build. The exercise establishes coverage
of these decisions only. Resource exhaustion, broader robustness,
scientific use and production replacement remain separate.

[tie-base]: https://github.com/edithatogo/rare-venomics/tree/5ede4a25f061db04105c60d42e717ff671805738/tools/sesame-rs
[tie-en]: ../../../tools/sesame-rs/crates/meth-enrichment/tests/qualification.rs
[tie-p]: ../../../tools/sesame-rs/crates/meth-preprocess/tests/dpb_stages.rs

### Enforce the draw limit at both exact endpoints

The [Rust diagnostic][urn-work-limit] used to return an exact zero
or one for some requests above the documented limit. It evaluated
the support before checking the draw count. The [independent
contract][urn-reference] already rejected all such requests. The
diagnostic now checks valid inputs against the limit before either
shortcut. The recurrence, native method and threshold stay unchanged.

The [tests][tie-en] include the following two invented cases. With equal
odds and a budget of zero, the endpoints at 1,000 draws are exact. At
1,001 draws both cases must return `WorkLimit`, even with the largest
transition budget.

| Red | White | Cutoff | At 1,000 | Old at 1,001 |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,000 | 0 | 1 | 1 |
| 1,002 | 1 | 1,002 | 0 | 0 |

Two interior cases spend 13 and 1,999 transitions. Each succeeds at
the limit and one above. One fewer must fail. A local Linux x86-64
comparison used seed 20261229 to generate 64 sets of three requests
above the draw limit. Both exact endpoints changed in every set.
All 64 interior requests already failed as required. Reducing one
example of each endpoint while preserving the discrepancy produced
the two regression cases above. Among 4,374 distinct requests,
including small populations, only 137 over-limit endpoints changed.

The tests compare all 9,330 ordered probability families of length
one to five over `{0, 1, 2, 4, 16, 64} / 64` with an integer count
of terms at or below each threshold. An independent rational
calculation matched all 44,790 adjusted values exactly. A separate
six-term example checks a tie that crosses the decision threshold
when a later rank supplies the minimum.

The [named view test][urn-axis] reorders all three features and
both assays together in 12 ways. It verifies the original bits,
the reason for each hold and the visible values. Swapping only
the assay labels of the status plane must fail.

These tests cover the stated input domains. The wider fault matrix,
consumer resource observations and scientific qualification remain open.

[urn-work-limit]: ../../../tools/sesame-rs/crates/meth-enrichment/src/statistics.rs
[urn-reference]: ../../../scripts/tests/test_meth_enrichment_contract.py
[urn-axis]: ../../../tools/sesame-rs/crates/meth-types/tests/observed_values.rs

### Time the checked views on the fixed mapping fixture

The [mapping comparison][view-receiver] records four separate elapsed
times for the C build, C run, R run and Cargo invocation. Each spans
the Python call to start and wait for the command, including process
setup. Cargo may compile. The C and R calls perform different work
from the Rust call. Keep these observations separate.

The [Rust example][view-rust] accepts `--stage-times NEW_PATH` after
`--input-audit NEW_PATH`. The optional clock starts just before axis
validation. It records 15 cumulative offsets in nanoseconds and writes
them after the standard output flush. The first five cover axes,
the source view, the audit file through close, the mapping plan and
the output header. Each of three policies adds its projection, checked
view and row output through cleanup. The last covers the output flush.
Individual spans can round to zero. Both the command and the sequence
must take positive time.

The receiver checks order, completeness, units and containment, then
subtracts consecutive offsets. A missing or invalid clock stops the
receipt. It cannot replace a comparison. Check all 16 input cells,
36 Rust outputs and 22 results per native reference. Retain the one
missing-first difference. The input values are invented. A checked
view validates the buffers that the example exports. No additional
assay or independent performance observation is implied.

Eight local timed runs reproduced the original audit and output files
byte for byte. A review found that stalled clocks could pass. Three
regressions now reject them. Cleanup initially fell in the next interval.
It now finishes before the export mark. The local reader also rejected 135 altered
timing tables.

A separate local diagnostic used the release build with Rust 1.95.0.
It kept the input audit on for every invocation. It compared the previous
example with the candidate with clocks off, then compared clocks off
and on using the same candidate executable. Each cycle used all six
orders. Keep one cycle for warmup and use five for measurement. Each
mode had 30 measured child processes on the same runner.

The preliminary medians were 1,014,213 ns for the prior command,
979,261 ns with clocks off and 981,429 ns with clocks on. Each series
failed the declared stability screen. The difference between sorted
observations 27 and 4 exceeded one fifth of the median. All 108 calls
preserved the invented inputs and outputs. The central F04 evaluator
returned inconclusive for both comparisons. The plan digest is
`d8e3cc2319930309b2bc076cc0ba4bc968f71812a6942f63c4e6926d6698b726`.
The preliminary summary digest is
`d3d5f37f0404ac76c8470327e55b9449fa077756e81456ea400f0158ec873f28`.

Leave protected PR and main checks, independent matched runner blocks
and timings inside the native fit open.

[view-receiver]: ../../../scripts/qualify_mapping_comparators.py
[view-rust]: ../../../tools/sesame-rs/crates/meth-preprocess/examples/qualify_mapping.rs

### Measure the whole-family native call on invented data

The [named-scale test][timed-scale] keeps the existing receipt and
fit summary. Each summary time covers both the native call and its
external checks. The separate `stage-times.tsv` gives 14 consecutive
intervals in the same R process. To identify each measurement, retain
the Actions run, job and attempt alongside the source revision and
sample count in the [runner archive][timed-scale-job]. A process ID
can recur in containers.

The first seven intervals cover generation, file and manifest output,
named study input, identity checks, release of the original matrix,
family selection and verification. The primary and sensitivity families
each have three intervals. The fit includes row selection, matrix
slicing and the entire unchanged [consumer][timed-scale-consumer].
The check includes feature order, the independent ordinary regression
calculation and the probability, adjustment and interval checks. The
third interval builds the summary and collects garbage. The final
interval writes summaries and hashes, rechecks inputs and captures
the R session. Timing table output and final receipt work fall outside
the 14 intervals. Check that the total elapsed reading in the receipt
covers all 14 intervals when receiving each run.

Elapsed time includes child waits. User and system CPU seconds come
from the R process alone. Offsets are relative to the initial
`proc.time()`. Adjacent times can tie at clock resolution. Missing,
duplicate or out-of-order stage labels fail, as do decreasing clocks
and an elapsed clock that never advances. The optional Linux `VmHWM`
reading is the R process peak up to the sample taken before the final
receipt and temporary file cleanup. It has no stage attribution.

The test keeps 408,966 invented rows, 22 or 36 sample columns and
the two full families of 388,717 and 396,817 rows. The fit interval
does not separate moderation from model fitting or multiple testing.
The ordinary regression check supplies no independent empirical Bayes
reference. These readings establish no performance, scientific or
owner-device acceptance. Independent matched runner blocks and
separate timings inside the consumer remain open.

[timed-scale]: ../../../scripts/tests/test_native_named_scale.R
[timed-scale-job]: ../../../.github/workflows/native-named-scale.yml
[timed-scale-consumer]: ../../../scripts/native_named_consumer.R

### Test the incoming family independently of the probability check

A missing term can change adjusted probabilities. The earlier test changed
both family length and the adjustment, so a failure alone could not show
which guard worked. The new [exchange test][tie-en] uses three rows with
all probabilities and adjustments equal to one. Removing the last row or
adding one duplicate must fail on length alone. Four other cases change
only a set identifier, red count, white count or fractional overlap.

The separate two-draw case uses three balls of each colour and equal
odds. The overlap 1.75 requires the reported count one. Its inclusive
tail is 4/5. Reporting two for the same overlap must fail.

On Linux x86-64, an offline Rust 1.95.0 comparison started from
[the merged code][exchange-base]. Each trial changed one expression in
a fresh copy and rebuilt the affected integration tests with one build
job and one test thread. The panel comprised 30 changes in the urn,
adjustment or receipt logic and 16 in the named views or status flags.
The first run used 30 tests across three suites. Thirty-nine changes
caused a failure and seven went undetected. With the two additional
tests, 36 changes failed an explicit assertion and ten stopped at an
unexpected result during unwrapping. All seven earlier misses failed
an explicit assertion. Both runs passed their unmodified checks before
and after the trial. The exercise covers these 46 changes only.

[exchange-base]: https://github.com/edithatogo/rare-venomics/commit/12705f6f90811916c98ac93f67dbf1ff45e8b736

### Compare validation of adjacent missing-value masks

The two local CPU profiles used R 4.5.0, limma 3.66.0 and a requested
10 ms sampling interval. They ran the unmodified synthetic scale test
from `90c48010`. On the 22-column fixture, 1,501 of 4,624 samples inside
the native call included the rank check. On the 36-column fixture, it
was 1,459 of 4,410. These counts describe sampled stacks. Waiting and
child CPU time fall outside the profiles.

The [trial patch][adjacent-patch] changes a disposable copy in the
[scale workflow][timed-scale-job]. With a fixed design, identical
finite-value masks select identical design rows. Reuse only the last
successful validation within the same call. Recheck every changed mask,
even if the two rows contain the same number of missing values. Each
arm still fits every row of the full family. The original consumer
remains the default.

The [protocol][adjacent-plan] fixes the question, input identities,
order and limits. Arm A uses the reference. Arm B uses the temporary
copy. The [paired test][adjacent-test] counts direct rank checks on
30 invented rows and exercises rank and residual degrees of freedom
failures. Each arm then runs a fresh R process per invocation.

The first pair compares [digests of complete results][adjacent-digest]
for all ten columns of both families. Exclude that pair from timings.
The four measured pairs run in AB, BA, BA, AB order without result
hashing or CPU sampling. They retain the same diagnostic boundaries.
The parent reports elapsed seconds around each child. The stored
intervals cover the separate fit and external checks. Compare all
inputs, family counts, aggregate errors and holds. Check interval
order, continuity and containment against child and parent clocks.
A zero exit status for each child cannot establish completion. The
comparison needs the completion receipt written after the final source
checks, the job result and separate receiving verification.

The container uses what remains of a 38-minute budget after setup.
The step can run for 40 minutes including the image pull. The job
limit is 45 minutes to leave time for uploading partial results.
A timeout or missing evidence remains a failure.

Use the median whole command time on 36 columns as the primary
outcome. Report the smaller fixture separately. Flag a within-arm
range above one fifth of its median or a peak RSS increase above
five percent. Keep outliers and failed runs. Each job contributes
at most one block. Repeats on the same runner cannot supply the
independent blocks needed for a decision.

This experiment neither changes the reference pin nor accepts a
performance or scientific claim. It tests how a change in validation
affects the cost of the whole command. Factorisation reuse inside
limma remains a separate owner decision.

[adjacent-patch]: ../../../research/patches/native/adjacent-rank.patch
[adjacent-plan]: ../../../research/qualification/t07-measurement-2026-12-29/rank-protocol.json
[adjacent-test]: ../../../scripts/tests/test_native_rank_reuse.R
[adjacent-digest]: ../../../scripts/tests/record_native_fit.R

### Compare the synthetic R reference on both Linux architectures

The compiler jobs can check all 1,018 [invented rows][dpb-input]
against one [frozen R output][dpb-output]. The new test uses the
[existing comparison][dpb-compare] in the default, all-feature and
no-default-feature builds. The separate x86-64 job still runs the
[pinned R driver][dpb-driver]. It compares the Rust result with that
fresh output before requiring an exact byte match between the two
R tables. A change in formatting alone can fail the latter check.

The reference jobs on PRs 545, 546, 547, 548, 551 and 553 and their
main runs all recorded the same input and output hashes. The
[main run for PR 553][dpb-receive] supplies the latest of these
12 records. On 29 December a clean
installation of all 111 [locked packages][dpb-lock] reproduced them
twice using R 4.5.2, serial preprocessCore 1.72.0 and the eleven
[verified sources][dpb-sources]. MASS and dplyr reported builds under
R 4.5.3. The lock and the driver were unchanged. The output is
103,333 bytes with SHA-256
`596f66379bbefb0c29bafee89fc51850de21036e38916628caa16bd94809591b`.

The 18 cases contain 180 nonlinear dye rows, eight linear dye rows,
214 detection rows and 616 background rows. The three expected
errors cover 206 rows. Check their original signals, masks and views
too. Require exact keys, order, masks, missingness and error status.
Finite values retain the absolute or relative tolerance of 1e-12.

On local x86-64 both Rust 1.95.0 and 1.100.1 accepted the unchanged
output. Each rejected 216 single-field changes, 42 numerical cases
and seven structural changes before the byte check. Four changes
passed those checks and failed byte equality. They altered line
endings, a final newline, decimal formatting or one value inside
tolerance. These are the same 269 changes on each compiler.

Check each hosted compiler log for `stage_fed_frozen_r_reference`
and the separate fresh comparison before recording hosted parity.
The frozen fixture supports a comparison against the same R values
on each runner. It provides no Arm64 R execution, bitwise identity
between Rust builds, full-array validation or scientific admission.

[dpb-input]: ../../../tools/sesame-rs/crates/meth-preprocess/tests/fixtures/dpb-stage-inputs.tsv
[dpb-output]: ../../../tools/sesame-rs/crates/meth-preprocess/tests/fixtures/dpb-stage-reference.tsv
[dpb-compare]: ../../../tools/sesame-rs/crates/meth-preprocess/src/dpb/parity_regressions.rs
[dpb-driver]: ../../../scripts/tests/sesame_stage_reference.R
[dpb-receive]: https://github.com/edithatogo/rare-venomics/actions/runs/52535801188/job/162540653799
[dpb-lock]: ../../../research/qualification/rare-disease-foundations-2026-12-14/technical-array-comparison/r-runtime-explicit.txt
[dpb-sources]: ../../../research/qualification/rare-disease-foundations-2026-12-14/technical-array-comparison/r-source-intake.json

### Check exact bytes after numerical parity

The local installed hook on the [PR 555][stage-source] tree covered
13 of 16 changed lines. Three lines comparing the fresh R output
with the frozen file ran only in the separate R job. The patch fell
below the 90% requirement. The merge preceded that result. Retain
both the failed attempt and the original benchmark observations.

Use one [full-stage comparison][dpb-compare] for the ordinary suite
and the pinned R job. A second local test changes LF to CRLF. The
parser reads the same 1,018 rows and all numerical checks must pass.
Only the final byte comparison should reject this input. Removing
that comparison must break the test.

Check coverage from the repair base and across the original change.
Require the live R output on x86-64 as separate evidence. The
ordinary suite exercises the frozen file on both architectures.
Neither the assertion test nor the earlier timing runs certify a
production change.

[stage-source]: https://github.com/edithatogo/rare-venomics/pull/555

### Receive the frozen reference repair and the rank trial

[PR 556][three-repair] restored the exact-byte test. Both
[the PR][three-ci] and [main][three-main] passed all 44 verification
checks. Coverage was six of six changed lines for the repair and 19
of 20 against the parent of PR 555. The failed PR 555 check stands.
Across the two events, 36 instrumented jobs and 70 uploads stayed
within their recorded budgets. Sampled counters can miss a peak.

Keep the original rank check. The series using the [paired protocol][adjacent-plan]
on `a0386a60` stopped after two of six planned dispatches. Each size
had two jobs. Each job ran both arms once to warm up, then four
measured pairs. All four jobs passed the output checks. The median
elapsed times below cover the whole child process in seconds.

| Job | Columns | Original | Adjacent masks |
| --- | ---: | ---: | ---: |
| [First primary][three-r1] | 36 | 57.3145 | 44.6270 |
| [Second primary][three-r2] | 36 | 64.2880 | 50.7555 |
| [First secondary][three-s1] | 22 | 55.2070 | 41.1585 |
| [Second secondary][three-s2] | 22 | 56.1350 | 42.4090 |

The local six-run plan was fixed at 16:46:03 UTC on 29 December
with SHA-256
`6091971b5e3d7e7bf65cf9004598ee397a13f8dcd3a5061f2c14da755782c694`.
The primary jobs used different processors and kernels. The first
ran on AMD EPYC with the Azure kernel. The second ran on Intel Xeon
with the AWS kernel. The prespecified rule stops the series at a
primary runtime change. Keep the four unrun dispatches in the
denominator. The two secondary jobs share a runtime but cannot
complete a six-job series. Neither size establishes a performance
gain. The test changes no production fit or default.

[three-repair]: https://github.com/edithatogo/rare-venomics/pull/556
[three-ci]: https://github.com/edithatogo/rare-venomics/actions/runs/52585342753
[three-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52593929157
[three-r1]: https://github.com/edithatogo/rare-venomics/actions/runs/52606974784/job/162787117637
[three-r2]: https://github.com/edithatogo/rare-venomics/actions/runs/52609134498/job/162794529335
[three-s1]: https://github.com/edithatogo/rare-venomics/actions/runs/52606974784/job/162787117068
[three-s2]: https://github.com/edithatogo/rare-venomics/actions/runs/52609134498/job/162794528811

### Check the first source within each target

The [mapping suite][three-mapping] missed two changes to the
[projection][three-method]. Limiting each target to two sources
lost the third measurement. Requiring source index zero for the
first-row policy lost the first member of a later target.

Use two targets in reverse order of appearance. The first source
stands alone. The other three have beta values of 1, 4 and 10
sixteenths. Test every combination of measured, missing, failed
and QC-held values on one invented assay. Of the 64 cases, 37
have at least one QC hold. Of the 27 remaining cases, nine have
a usable first row and 19 have at least one usable measurement.
The mean of each nonempty subset is exactly representable.
Check both outputs, contributor counts, status and source reasons
under all three selection rules.

To reproduce the two misses, use the [single-change procedure](#repeat-the-fault-checks)
with `meth-preprocess` and `measured_mapping_srs10`. Compare the
original suite at `a0386a60` with the extended suite. In one copy,
change `members.iter().enumerate()` to
`members.iter().take(2).enumerate()`. On a fresh copy change
`position == 0` to `source == 0`. With all values present, the
first change gave two contributors instead of three. The second
gave zero instead of one. Keep the singleton count at one.

The original 11 tests rejected 12 of 14 individual changes.
The added test rejected ten, including both misses. All 28
restorations matched their own executable hashes and outcomes.
These trials used Rust 1.95.0 with all features on Linux x86-64.
An earlier substitution failed to compile and earned no credit.

Two independent agents checked the local evidence. The first logs
lacked exact commands. A follow-up captured commands and compiler
identities for Rust 1.95.0, 1.97.1 and 1.100.1.
The nine local invocations used three compilers and six different
binaries. Each compiler produced the same binary for default and
all features. Keep hosted checks separate. Require the named test
on both architectures before recording hosted coverage. This
synthetic case supplies no new probe mapping, device qualification
or scientific admission.

#### Check assay and target order separately

A separate local comparison used the same 68 files in the Rust workspace at
`a0386a60` and `14e56508`. Keep source order fixed. For each of
256 invented families, reverse the assay order and the target
order in separate runs. Compare by ID. The original families have
6,408 target and assay combinations, including 924 without a
source. Values are multiples of 1/1024 between zero and one.
Compute each mean as a rational number before rounding once to
binary64. Compare the bits, missingness, status, counts, source
reasons and ordered membership for each rule.

All 57,672 output rows matched on Linux x86-64 with Rust 1.95.0,
1.97.1 and the restored 1.95.0 build. Reusing the first assay for
values changed 728 of 768 trials. Reusing it for flags changed
all 768. Both substitutions already failed two existing tests.
Using absolute row zero changed 597 trials. Keeping at most two
members changed all 768. For each change take the first differing
example. Remove one assay, source or unused target at a time
while preserving the same policy and field error. Across 369
deletion checks, none of the nine final single deletions retained
the error. This establishes local minimality only.

The first verifier missed edits to a source hash, two run hashes
and a count. The separate receiver verified the Git files and
regenerated the report. It rejected 58 changes including those
four. A second clean build reproduced all 22 records. Check the
independent manifest against
`a05eea0c9a9dea668c3a5c4eb011c93f24c2416580cefc11ddde6d58aee5d19b`
before reusing that evidence. The reversals are paired checks.
No resource, production or platform qualification follows.

[three-mapping]: ../../../tools/sesame-rs/crates/meth-preprocess/tests/measured_mapping_srs10.rs
[three-method]: ../../../tools/sesame-rs/crates/meth-preprocess/src/mapping.rs

### Measure serial launches in the synthetic Nextflow check

P02 covers the driver and its serial waited-child measurements in this
increment. Use the existing [Nextflow procedure](../../../tools/nextflow/README.md)
on both the PR merge and main. Keep the two original Silver fixtures,
six trials and their negative controls. Require byte agreement with
each direct command after restart. Match the workflow, the
[driver](../../../scripts/nextflow_qualification.py) and the
[measurement helper](../../../scripts/performance_profile.py) to the
digests in `identity.json` before using the report.

Read the two `native` entries in `report.json`, then the six `trials`
in execution order. The Linux driver waits for one child at a time.
Check that each `process` record identifies the same driver within a job
and that each closing snapshot matches the next opening snapshot.
The child PID identifies the direct launch. It cannot identify individual
Nextflow tasks or their workers. Hold a repeated PID for inspection
because Linux can reuse process IDs.

- Divide `elapsed_ns` by one million and round to recover `wall_ms`.
  This includes launch, waiting and JVM startup. It excludes installation.
- Compare `before` and `after` with `waited`. Both snapshots come from
  `RUSAGE_CHILDREN`. Subtract user and system CPU seconds separately.
  Add the two differences, multiply by 1,000 and round to recover
  `child_cpu_ms`. Filesystem input and output count operations.
- Read `child_high_water_kib_to_date` from the closing snapshot.
  Linux reports a lifetime maximum in KiB across the driver's waited
  children, including earlier runtime checks. A zero increase is valid.
  The maximum cannot establish the memory used by an individual trial.

A launch error has no child observation. On timeout the driver
signals its new process group and reaps the direct child. Missing or
inconsistent counters fail the check. Keep the exit status and bounded
error category in the report. Distinguish a completed nonzero exit
from a timeout or launch failure.
The driver discards incomplete output. Brief tasks may have missing
or zero sampled RSS in their TSV traces. A cache hit can repeat earlier
task measurements. These observations carry no performance acceptance.
The result index still governs reuse across runs.
