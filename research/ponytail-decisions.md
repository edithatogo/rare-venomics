# Ponytail review and decision register

Updated 22 November 2026. Ponytail was applied to source selection, dependency
reduction, sequencing, implementation scope and publication bundling. These are
engineering/research planning decisions, not an independent scientific
certification, institutional approval or journal acceptance prediction.

This current register supersedes earlier ambiguous references to two different
limma-rust projects. Historical source findings remain explicitly scoped in the
[backend audit](methylation-backend-audit.md).

1. Aspect: Dependency-ordered execution

   Decision: Adopt

   Reason and evidence: Complete prerequisites before their consumers; T07
   selected-method acceptance precedes T02, with task-level dependencies in
   Conductor

2. Aspect: Initial track completion

   Decision: Record actual bounded results

   Reason and evidence: All 29 registered accessions catalogued through source
   APIs; fork LM01a/LM02a complete and archived; scientific, historical-identity
   and device gates remain visible

3. Aspect: Multiple languages

   Decision: Rust > Julia > Python > R among suitable choices

   Reason and evidence: Prefer established capabilities and preserve independent
   oracles; no mandatory multi-language runtime bundle

4. Aspect: Arrow/Parquet

   Decision: Adopt for actual tabular boundaries

   Reason and evidence: Existing engines avoid custom transport; cross-language
   semantic equality still requires a consumer test

5. Aspect: Dense assay storage

   Decision: Preserve labelled/chunked matrix representation

   Reason and evidence: Avoid a huge long-form table solely for Parquet

6. Aspect: Medallion

   Decision: Adopt logical Bronze/Silver/Gold

   Reason and evidence: Low-cost provenance and admission boundaries; no
   automatic release permissions

7. Aspect: Service-backed lakehouse

   Decision: Defer

   Reason and evidence: No demonstrated need for Delta/Iceberg, distributed
   catalogue or orchestration

8. Aspect: Conductor

   Decision: Reuse pinned source and project context in both repos

   Reason and evidence: Source actually installed; host auto-activation remains
   unobserved

9. Aspect: Central standards/templates

   Decision: Reuse applicable policy, no estate-wide changes

   Reason and evidence: Existing scientific-native and Rust standards cover this
   work; no unrelated starter/runtime

10. Aspect: Actual limma fork

    Decision: Continue qualifying the MassDynamics-derived owner fork

    Reason and evidence: Historical 104-test baseline; LM01a added 30,840 fresh
    R comparisons with 110-test suites; merged LM02a has 113-test suites. These
    are successive evidence snapshots, not methylation admission

11. Aspect: Fork improvements

    Decision: Retain completed reference/harness work; qualify the production
    consumer next

    Reason and evidence: Shared ambiguous-ID rejection and exact fresh named
    alignment are implemented; seven historical positional cases, production
    consumption and actual-device qualification remain open

12. Aspect: faer/statrs

    Decision: Conditional new-dependency experiment in the actual fork

    Reason and evidence: Neither is installed there; preserve rank/pivot/tail
    semantics and qualify affected callers

13. Aspect: SeSAMe2

    Decision: Qualify existing C CLI before a rewrite

    Reason and evidence: Author R comparisons already exist; resolve source
    terms, annotation and real export precision

14. Aspect: SeSAMe-rust

    Decision: Optional bounded roadmap, not initial prerequisite

    Reason and evidence: Reader/adapter work has bounded conformance batches; a
    full preprocessing ecosystem has multiple separately validated stages

15. Aspect: IDAT reader candidate

    Decision: Hold adoption pending parser/provenance qualification

    Reason and evidence: Source findings and copied-routine attribution require
    reproduction/clarification, not assumed equivalence

16. Aspect: HPO/ontology/interval libraries

    Decision: Use needed existing functions

    Reason and evidence: Preserve complete source annotations; do not replace
    missing metadata by inventing phenotypes

17. Aspect: Polars/petgraph

    Decision: Use for actual table/graph consumers

    Reason and evidence: One representation per stage; avoid a new framework or
    package collection

18. Aspect: DMR/probe-aware enrichment

    Decision: Retain exact validated method until equivalent replacement passes

    Reason and evidence: Generic intervals/GSEA do not reproduce regional
    inference or probe-opportunity correction

19. Aspect: Python

    Decision: Optional specialist role

    Reason and evidence: MOFA or a needed existing exporter may avoid custom
    science; no general orchestration requirement

20. Aspect: Experimental Rust AD/GPU

    Decision: Defer to a specific model need

    Reason and evidence: Enzyme or a GPU alone is not a publication claim;
    compare model-level accuracy and total cost

21. Aspect: 450K/EPIC comparisons

    Decision: Supporting qualification by default

    Reason and evidence: Exact proposed cohorts have prior joint reuse; test a
    specific transfer/uncertainty issue

22. Aspect: Clinical paper bundle

    Decision: E0 + E2 + E3 first, technical work in support

    Reason and evidence: Stronger than one manuscript per capability; change
    scope when novelty or data changes

23. Aspect: Cross-disease/multi-omics

    Decision: Conditional later extension or one coherent study

    Reason and evidence: Native controls, molecular mechanisms, pairing,
    independence and held-out outcomes first

24. Aspect: Journals

    Decision: Clinical fit and achievable scope

    Reason and evidence: Molecular Syndromology/EJMG first where appropriate;
    OJRD, paediatric, JIMD Reports/JIMD or bioinformatics routes depend on the
    actual claim

25. Aspect: Continual literature mapping

    Decision: Existing weekly automation plus N0–N3

    Reason and evidence: PubMed/OpenAlex/Europe PMC/Crossref and repository
    evidence; no custom crawler/service

26. Aspect: GEO rights

    Decision: Positive source evidence, not blanket unknown

    Reason and evidence: Separate research use, distribution, article licence
    and institutional/hosting decision per artifact

27. Aspect: Hugging Face

    Decision: Reviewed metadata subset published; raw mirroring pending

    Reason and evidence: Publication used the Hub UI, not an observed GitHub
    workflow run; the three archives, 3,828,981,760 bytes, remain local. See the
    [publication receipt](qualification/hf-metadata-publication-2026-11-22.json)

28. Aspect: Official local runners

    Decision: Actual owner-device evidence required

    Reason and evidence: Fork has a real manually invoked workflow; cloud test
    does not meet this gate

## Review procedure

At N0/N1 and N2/N3 ask which existing tool or dependency removes a real
requirement, what source revision and licence apply, and which small test
accepts the change. Record retain / replace / remove / defer. A new Rust stage
does not require a speed claim, but an asserted speed benefit needs a
comparison.

Prefer a bounded upstream-compatible addition over a private reimplementation
when the method is already available. Do not send upstream messages or PRs
without authorisation. Owned-repository context changes and the existing-corpus
check are recorded in [setup evidence](qualification/setup-receipt.md).

A failed or redundant experiment can remain useful supporting validation.
Preserve frozen analyses, report negative transfer and uncertainty, and do not
manufacture a paper from every library, ontology, model or port.

## Continued implementation — 22 November 2026

- API catalogue: the small Rust client completed metadata retrieval for all **29
  registered accessions** through official E-utilities/GEO and PRIDE interfaces,
  with JSONL boundaries and response receipts. These are source metadata
  records, not 29 independent rare-disease cohorts or 29 raw-data transfers; see
  the [qualification receipt](qualification/api-catalogue-2026-11-22.md). No
  dataframe engine is needed for source JSON.
- Minimal medallion: one Hugging Face dataset, GitHub-owned code/manifests and
  source-specific object records. A reviewed metadata subset is published
  through the Hub UI; the three locally verified archives remain unmirrored. The
  publisher's source-bound checks pass, but neither those checks nor this UI
  publication establishes an executed GitHub publication workflow or
  owner-device runner. The official Hub client remains a justified Python
  operational boundary; do not reimplement authentication, chunking, resumable
  upload or Hub commits in Rust.
- Numerical backend: retain the MassDynamics-derived owner core first.
  [LM01a](https://github.com/edithatogo/limma-rust/blob/bc167f3bc25c4a927e468b0c0f6b24d68bdc156a/conductor/archive/lm01a_reference_20261122/index.md)
  completed independent public synthetic R generation: 117 byte-identical
  reference files, 30,840 comparisons and full 110-test debug/release suites.
  [LM02a](https://github.com/edithatogo/limma-rust/blob/bc167f3bc25c4a927e468b0c0f6b24d68bdc156a/conductor/archive/lm02a_fixture_identity_20261122/index.md),
  merged in [PR #4](https://github.com/edithatogo/limma-rust/pull/4), adds
  shared identifier hygiene and strict fresh named alignment, with 113-test
  debug/release suites and all 563 input/reference files unchanged. The seven
  historical positional cases are not fully sample-identity qualified; the
  production consumer, owner-device and methylation gates remain open. Evaluate
  sinmojito only for a concrete extra method; agreement between two ports is not
  an independent reference.
- SeSAMe Rust: use the expanded existing-reader search; prefer a bounded Cyanea
  conformance/fix experiment over a second generic parser. Native QCDPB stages
  follow independent references, not a complete ecosystem rewrite.
- Decision support: eligibility precedes subjective score/rank sensitivity.
  Reuse Voiage's Rust EVPI only when coherent uncertainty draws and utilities
  exist. Do not add a decision framework for a small options table.
- Paired cohorts: GSE154566 adds 233 verifiable paired blood specimens, with
  family clustering and possible prior-publication overlap. Ordinary pooled
  concordance is mature; assess whether a frozen policy improves held-out
  disease effects.
- Execution: implement, review and archive each completed bounded track.
  Preserve incomplete parent scientific/device milestones. Use agent batches and
  measured durations; no human-effort estimates or fabricated delivery times.

See the [new Rust search](qualification/rust-backend-search-2026-11-22.md) and
[paired/decision review](qualification/paired-calibration-review-2026-11-22.md).
These are source reviews; implementation-specific receipts govern what actually
ran.

## Repository and integration refinement — 23 November 2026

Retain the two projects and the central policy source. Limma owns the numerical
API, independent oracle and canonical contract; atlas owns source/admission,
preprocessing and the receiving adapter. The
[repository integration contract](repository-integration.md) records the exact
ownership and producer-first update sequence. Independent source work and
producer CI can run alongside the receiving work once a real immutable producer
commit exists.

Use native Git hooks and the existing strict verifiers, with the exact central
privacy scanner. No hook framework or shared package is justified for these two
small wrappers. The actual committing index must be scanned, including alternate
indexes, and the tested working tree must match it. Clone-local installation and
server-side required checks remain distinct.

Use the existing Rust numerical operations through one thin named boundary.
Reuse the already-present development CSV/Serde support for a synthetic exporter
and the existing atlas Python environment's standard library for its receiver.
This avoids a new numerical dependency, a language bridge and a second
implementation of inference. The numerical contract does not include production
raw-data parsing.

Keep real exporter round-trip tests in Cargo's ordinary target selection. The
pinned cargo-llvm-cov native defaults exclude example files from coverage
reporting; its unsupported all-default override would require duplicating
toolchain/vendor/test filtering. Preserve those defaults and disclose that scope
while requiring the executable tests, rather than transform reports or claim
coverage that was not measured.

The source/sample boundary validates declarations and keeps unresolved evidence
held. Reusing already-locked Serde for strict duplicate-field rejection is
justified by an independently reproduced parser ambiguity. No new scientific
admission rule or identity inference is introduced.

## Preprocessing and cohort curation — 23 November 2026

Retain the existing SeSAMe2 CLI for the bounded HM450 raw/Q candidate. The
[qualification contract](preprocessing-qualification.md) uses complete pinned
public inputs, an independent signal-level reference and actual named exports.
A small standard-library checker in the existing developer environment is
sufficient; no Rust preprocessing port, new runtime dependency, managed storage
or orchestration service is justified. Fresh R execution is a test reference,
not a mandatory Atlas production runtime. Record both software terms and actual
build warnings; scientific, platform and device acceptance remain distinct.

Keep the serializer's binary32/six-significant-digit behavior explicit. Report
observed beta/M loss and endpoints; do not choose a scientific tolerance from
those same observations. Qualify a higher-precision export or accept a declared
scientific error budget only for its actual future consumer.

Reuse the existing sample contract for [cohort-source
curation](qualification/t01-cohort-curation-2026-11-23.md).
The 341-record inventory retains 257 held declarations and 84 explicit KMT2D
review-scope exclusions. Source-control labels, historical classifier splits and
array keys do not assign new analysis controls, independent participants or
replication partitions. Resolve source crosswalks, identities and missing
covariates in parallel before jointly freezing the analysis manifest.

## QC receiving and scanner reconciliation — 23 November 2026

Retain the existing C producer and source-level R oracle. The
[bounded QC receiver](qc-qualification.md) extends existing Atlas helpers with
no
new package, language bridge or numerical implementation. Native R's 65-field
panel and separately labelled published-list GCT arithmetic are distinct
contracts. Actual p-value serialization passes; four QC fields differ at minimum
beads zero. Preserve that negative result and select the intended semantics and
annotation explicitly before accepting a method. Do not invent a tolerance or
remove a disagreeing field. Original-byte bead and GCT set diagnostics explain
remaining method choices without a new generic data framework.

The production checker binds recipe lineage and bytes and writes failed receipts
for malformed compressed/CSV inputs. The portable test-oracle bead replay also
uses explicit failure checks under Python -O. These are concrete correctness
requirements identified by independent review, not speculative infrastructure.

Advance the native hook and hosted privacy action to the reviewed central
scanner
and explicitly include merge diffs in the strict native history scan. The actual
merge-only/then-deleted canary regression demonstrates the prior gap. Keep
central
standards authoritative and preserve all existing severity and coverage policy;
the latest standards registry edit is separate maintenance. Limma numerical code
and its existing Atlas producer pin remain unchanged.

Parallel [source follow-up](qualification/t01-source-followup-2026-11-23.json)
returned no new named joins. Retain 257 holds and 84 review-scope exclusions;
failed/challenged supplement retrieval and unmatched counts cannot become sample
identity. Current source/device/institutional limits affect their dependent
scientific steps; compute and available local technical work are not exhausted.

## Native QC successor — 23 November 2026

Select [native R missing-signal and GCT semantics](native-qc-semantics.md) in a
separate v2 contract. The concrete observed blocker requires one C assignment
change, its focused regressions and an exact curated extension input. Carry a
pinned patch and original licence notice in Atlas; no new repository, producer
API, runtime dependency or numerical port is justified. Bind the original
upstream/YAME revisions, canonical patch and resulting tree, and keep the
original v1 failure immutable.

The [complete successor run](qualification/t07-native-qc-2026-11-23.md) passes
all 66 QC fields, 1,945,708 p-value comparisons and 1,945,708 raw/Q preservation
comparisons. The real C regression fails on the original source and passes on
the patch. Reuse the existing receiver/helpers and require every complete
ordered
row; no tolerance changes or metric exemptions are introduced.

24 November scope reset: the original P1 study is E0+E2+E3, within-study
adjusted methylation effects and independent biological transfer. Accept
source-established molecular diagnoses without fresh variant adjudication. Use
only material independence, control provenance, rank and QC checks; no variant
study or private identity search. Proceed with the native 11+11 GSE97362
reference subset and a qualified R route, treating optional C/Rust replacement
as conditional on a real consumer need. Use GitHub-hosted Actions for
source/synthetic/technical CPU work; keep official owner-device qualification
and institutionally approved human-data execution separate. Hugging Face is
storage only. See [receiving
issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15) and
[aggregate source/design
receipt](qualification/t01-first-science-2026-11-24.md). Existing 257 holds, 84
scope exclusions and zero admitted remain until actual evidence changes them.

## 7 December — acquisition/orchestration review

Retain native Actions, frozen uv, current CLIs and the existing logical
medallion. See [friction, options, measured adoption trigger and bounded
plan](acquisition-orchestration-2026-12-07.md). Evidence retention is the
immediate concern; an orchestrator does not repair an expired artifact or a
denied credential. Pilot Snakemake only at the recorded threshold; defer Dagster
until a persistent asset-state need is observed. No new framework or scientific
admission.
