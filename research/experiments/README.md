# Reviewed inputs and reproducible experiment loops

[pipeline.json](pipeline.json) is the finite, source-bound execution plan for
the existing T08/T09 acquisition and publication route. It registers exact
input manifests, fixed compatible adapters and the intended conditional
scientific designs. [Conductor dependencies](../../conductor/dependencies.json)
remain the sole mutable readiness record; the runner reads those milestones
at execution. [source-dispositions.json](source-dispositions.json) maps all 29
registered datasets and the additional retained sources to their actual object
selection, source evidence and separate scientific requirements.

The first loop is a received engineering acceptance exercise (actual [8 December
receipt](../qualification/acquisition-admission-2026-12-08/README.md)): preserve
reviewed inputs
on Hugging Face, verify and retrieve their immutable bytes, run existing
receivers, preserve the actual outputs and interpretation, and verify the
result release. It introduces no statistical method, clinical analysis or
journal novelty claim. Hugging Face remains storage; execution uses the
reviewed GitHub workflow and existing modules.

## Rare-disease evidence graph and study designs

The [versioned study evidence graph](../study-evidence/README.md) reuses this
plan, the catalogue and retained immutable Hub read-back. It emits eligible
and excluded sample tables, requested contrasts, fixed design matrices and
missing/non-estimable factor reports for E2-E6. The public projection keeps
unavailable curated rows explicit and preserves the accepted selected40
Kabuki CpG scope. It does not activate a planned-science consumer, fit an
outcome, change a milestone or create a new publication route.

## Selected input releases

1. Registered release: `2026-12-08-t07-synthetic`

   Action and exact scope: Publish 28 original synthetic TSVs, independent
   receiving contract and notice

   Consumer: T07 receiving and common-region Gold projection

2. Registered release: `2026-11-22-metadata-subset`

   Action and exact scope: Reuse the 13-object published snapshot at
   `3f1cb8e64d8e31e7e40773441ba6266714569d05`

   Consumer: Preserve the original catalogue snapshot and its accepted result

3. Registered release: `2026-12-08-geo-originals`

   Action and exact scope: Publish the three previously qualified,
   byte-identical GEO archives and a versioned notice

   Consumer: Storage now; scientific E0 remains held

4. Registered release: `2026-12-08-cpic-change-history`

   Action and exact scope: Publish the two exact CC0 CPIC change-history/licence
   files and a notice

   Consumer: Reference preservation only

5. Registered release: `2026-12-08-lysosomal-engineered`

   Action and exact scope: Publish 13 previously byte- and structure-inspected
   CC BY 4.0 engineered-model workbooks and attribution

   Consumer: Original-file preservation only

6. Registered release: `2026-11-25-v01`

   Action and exact scope: Reuse the four metadata/aggregate objects actually
   published at `f1d26042e9b1c4d087b84ef709ba5bbab3811e94`

   Consumer: Public reference context; these are not event records

7. Registered release: `2026-12-08-pipeline-notices`

   Action and exact scope: Reuse the received notice snapshot at
   `d942d13b421aa25b50903229aee1a19f8ecf4926`

   Consumer: Immutable historical notices

8. Registered release: `2026-12-08-lysosomal-additional`

   Action and exact scope: Preserve five further exact CC BY 4.0 workbooks

   Consumer: Storage only

9. Registered release: `2026-12-08-cellosaurus-reference`

   Action and exact scope: Preserve the exact minimised version-57.0 reference
   projection

   Consumer: Reference preservation only

10. Registered release: `2026-12-08-cpic-diplotypes`

    Action and exact scope: Preserve 15 exactly identified CPIC-curated
    workbooks with current CPIC-specific CC0 evidence

    Consumer: Reference preservation only; unresolved ID 1405723 excluded

11. Registered release: `2026-12-08-venomseq-originals`

    Action and exact scope: Preserve exact processed counts and the pinned
    public GEO metadata response

    Consumer: Storage only; descriptive protocol remains unfrozen

12. Registered release: `2026-12-08-skin-supplement`

    Action and exact scope: Preserve the attributed original CC BY 4.0 article
    supplement ZIP

    Consumer: Source document only

13. Registered release: `2026-12-08-acquisition-notices`

    Action and exact scope: Reuse the received notice snapshot at
    `13aff0eae005a01fecae14c74e51c922e16a2ed7`

    Consumer: Immutable historical source descriptions and attribution

14. Registered release: `2026-12-08-plos-supplements`

    Action and exact scope: Preserve two exact CC BY 4.0 supporting workbooks
    for DOI 10.1371/journal.pntd.0012072

    Consumer: Source preservation only; separate SEARCH/RAW files remain
    unselected

15. Registered release: `2026-12-08-catalogue-refresh`

    Action and exact scope: Preserve the five exact reviewed December metadata
    outputs and original acquisition receipt

    Consumer: Existing catalogue audit on the four fresh JSONL tables

16. Registered release: `2026-12-08-reconciliation-notices`

    Action and exact scope: Replace three current notices against the exact
    received acquisition-notice hashes; run last

    Consumer: Current source descriptions, attribution and governance scope

Each registration pins its manifest SHA-256. A publication-mode registration
is an authorised selection, not an upload receipt. The publisher records the
actual immutable Hub revision and verifies the entire selected inventory.
Existing catalogue and V01 snapshots remain bound to their original commits.
The original full 22 November manifest is preserved; the GEO supplement avoids
overwriting its intentionally different published metadata variants.

The selected molecular/engineered-source mirrors are storage operations. The
workflow downloads only the two input releases needed by executable adapters;
it does not send GEO molecular measurements or engineered-model tables into a
scientific consumer. CPIC, lysosomal and notice registrations have no invented
analysis stages. The source-disposition file records the remaining exact
rights, bytes, selection and scientific gaps without a blanket local-runner,
author-consent or institutional gate for eligible public storage.

## 10 December — processed originals and V01 receiving

The
[source follow-up package][source-followup-package]
adds one registration, `2026-12-10-methylation-processed-originals`, to the
29 existing releases. Its fourteen exact originals total 3,404,959,220 bytes:
thirteen supplied matrices from ten existing accessions and one processed
WGBS technical-reference table from GSE86832. Complete source SHA-256 and gzip
checks are received in the
[qualification record][qualification-record]
.
The
[manifest](../releases/2026-12-10-methylation-processed-originals/manifest.json)
also preserves its notice and qualification metadata. It activates no scientific
consumer; publication and immutable receiving remain separate outcomes.
The canonical 29-accession list and every prior registration remain unchanged.
GSE86832 is an additional technical source; its SuperSeries parent is not a new
cohort. Existing raw archives retain their own release identities. The
[received PR200 summary][received-pr200-summary]
records the previous package's actual four-release publication and read-back,
including its historical assurance failure without retrospective relabelling.

[source-followup-package]: ../qualification/source-followup-integration-2026-12-10.md
[qualification-record]: ../qualification/methylation-processed-originals-2026-12-10.json
[received-pr200-summary]: ../qualification/source-delivery-pr200-received-2026-12-10.json

V01 separately receives a
[pinned local source checker](../../scripts/v01_source_receive.py)
and
[actual structural result](../qualification/v01-source-receiver-2026-12-10.json)
for the expanded 2018 CSV and distinct historical service projection. This
adds no V01 scientific input release. Source identifiers and narratives are
absent from its output; clinical QC, independent event units and N1 remain open.

## Engineering N0/N1 and acceptance

**N0 question:** can the existing manifest publisher, named-artifact receiver,
common-region projector and central evidence contract form one independently
verifiable preservation loop? These components already exist. The useful
increment is immutable input arrival, complete retained outputs and a
result-bound interpretation, including rejected and held outcomes.

**N1 for the original received engineering loop:** use the seven reviewed
registrations and the
two named adapters in the plan. T07 uses the independent summary SHA-256
`c31c0b0dd87c193b58af009206c7aa43125746cee00e425521944f6235bf3665`.
The native input contains 28 files and 30,833 bytes, including 26 rows in the
producer's inner output inventory and two outer receipts. Its five frozen
regions retain two tested, two insufficient-common and one coordinate-conflict
disposition. The original saved result and Gold hashes are in the release's
[contract](../releases/2026-12-08-t07-synthetic/contract.json).

Acceptance requires:

1. Exact source identity, whole-object size/hash validation, approved source
   notices, immutable Hub read-back and verified arrival before consumption.
2. Existing receiving behavior on the same bytes, preserving the complete
   region family, nulls and held reasons. The catalogue adapter checks JSONL
   object structure and reports rows per table; it does not infer independent
   participants or claim a fresh API acquisition.
3. Actual results, Gold projection, execution/failure logs, parameters,
   environment, input receipts and interpretation retained as one attempt.
   Interpretation claims bind to result digests and literal JSON Pointer
   values, rather than a free-standing success narrative.
4. The pinned central schema and renderer validate the run envelope and produce
   canonical graph, BPMN and Mermaid files. Repository checks additionally
   verify retained bytes and claim/result bindings; schema validation alone
   does not read the artifacts.
5. The bounded output publisher verifies the complete generated bundle and
   immutable remote objects. Output-role releases cannot register themselves
   as inputs. Identical completed work is reused; conflicting bytes are
   rejected. Only the three expressly registered notice paths use exact
   preimage comparison before replacement.

The central standard is
`edithatogo/repository-standards@2806127b19b0f0d50a457586a553cf1b18c72351`;
both script and schema digests are in the plan. It remains the canonical
evidence contract. The original qualification bundles, original native run and
earlier failures remain unchanged. The source native artifact expires on
13 December 2026 at 09:08:57 UTC; the reviewed subset's permanent preservation
is now established by its actual Hub receipt. The original seven-release loop
and repeat are received; the six additional registrations comprise 24
source/reference
objects (31,385,912 bytes), five source notices and one current-notice release.
They retain the same two adapters and 164 held scientific cells. The older
notice
registration now reuses its immutable revision so a later current-notice update
cannot invalidate repeat verification of history. Each new source release still
requires actual transfer/read-back; registration alone is not completion.

**Bounded engineering refinement:** preserve two additional, already identified
PLOS supporting workbooks separately from the held proteomics SEARCH
publication. Its exact selector has been recovered; public source-path handling
needs a separately qualified transport. Preserve the five exact December
catalogue outputs already acquired
by run `47859547649`, and direct the unchanged catalogue adapter to their four
JSONL tables. This refresh tests integrity on the actual newer metadata; it does
not infer new biological units or acquire the listed original files. The two
workbooks total 1,183,612 bytes and the five tables total 2,191,208 bytes. The
additional source/reference selection is now 26 payloads totalling 32,569,524
bytes, with the five metadata projections counted separately. Source acquisition
and later hosted publication/read-back retain separate receipts. The original
November result, all previous releases and the failed first supplement attempt
remain preserved. Scientific stage definitions and their complete held family
remain unchanged; the E0 explanation now receives the owner's current-use
institutional confirmation.

## Intended scientific graph and factors

The plan currently contains 11 stages and 166 cells: two engineering/reference
cells and 164 scientific draft cells. Arrival and live milestone checks still
apply to the two executable designs. All 164 scientific cells remain explicitly
held in this registered automated pipeline. The [canonical selected40
status](../../conductor/tracks/t07-backend-qualification/n1.md) separately
records admission, the frozen N1 and independently received primary discovery.
Those scientific receipts do not promote these held pipeline cells or replace
their required execution and receiving evidence.

1. Stage: E0

   Intended structure preserved in the plan: Source, biological identity, native
   controls, age semantics and prospective QC

   Scientific condition: Actual source, biological-unit and QC admission;
   current-use institutional determination received

2. Stage: E2

   Intended structure preserved in the plan: GSE97362 discovery; declared
   primary design and separate prospective sensitivities

   Scientific condition: Final estimand, age-source choice, assay/probe criteria
   and N1

3. Stage: E3

   Intended structure preserved in the plan: Two candidate study cells;
   GSE116300 first, GSE218186 conditional

   Scientific condition: Independent admission, study-specific designs and
   frozen common-feature families

4. Stage: E4

   Intended structure preserved in the plan: Direct Sotos/Weaver joint contrast
   and frozen Kabuki effects

   Scientific condition: Shared-control covariance, independence and prospective
   practical margins

5. Stage: E5

   Intended structure preserved in the plan: Independent, complete pooling,
   simple partial pooling, conditional network prior

   Scientific condition: Whole-study/disease holdouts, train-only construction,
   ablation and negative transfer

6. Stage: E6

   Intended structure preserved in the plan: Methylation-only, expression-only
   and combined comparisons where pairing is proven

   Scientific condition: Exact participant/specimen/family linkage; no universal
   modality grid

7. Stage: T06

   Intended structure preserved in the plan: 25 source venom labels × 3 times ×
   2 control choices = 150 descriptive contrasts

   Scientific condition: Current source/output disposition and prospective
   scientific N0/N1; no independent-biological-replicate claim

8. Stage: V01

   Intended structure preserved in the plan: Structured source, deterministic
   extraction, conditional established-model baselines

   Scientific condition: Actual event sources, clinical QC, independent double
   annotation, event/source split and N1

9. Stage: V02

   Intended structure preserved in the plan: Animal/venom evidence linked to the
   clinical outcome stream

   Scientific condition: Proven animal/specimen/exposure linkage and an
   identifiable prospective question

E0 → E2 → E3 is the initial rare-disease route; E3 enables E4 → E5 and the
conditional E6 branch. T06 remains independent of irrelevant methylation
milestones. V01 and V02 retain their separate event and animal evidence owners.
The runtime-generated diagram is derived from the plan, with held factors
retained in machine-readable dispositions. There is no Cartesian expansion of
study-specific sensitivities, no invented patient/animal identity join and no
new scientific factorial grid for the lysosomal workbooks.

## Execution and iterative review

Use the existing [publication workflow](../../.github/workflows/publish-hf.yml)
with target `hosted-pipeline`. It gates the exact current main on successful
Strict CI, runs the locked tools, publishes registered eligible inputs,
inventories immutable releases, downloads only compatible inputs, executes the
ready cells and publishes the validated output bundle. Repository-scoped OIDC
is confined to publication steps. A main push starts a read-only wait for
completed,
successful exact-main Strict CI before the hosted publisher jobs can start.
The same workflow reconciles registered external arrivals every six hours
(17 minutes past hours 0, 6, 12 and 18 UTC); manual `hosted-pipeline` dispatch
is also available. Failed, cancelled, unknown or timed-out prerequisites and
source advancement block publication; rerun the existing publisher after
verification or use its existing manual route. GitHub may delay scheduled
starts. The inventory and main-push trigger do not execute arbitrary newly
arrived Hub content.

The transport entry points are `publish-inputs`, `inventory-inputs`,
`download-input` and `publish-bundle` in `tools/hf-release/pipeline.py`;
`scripts/experiment_pipeline.py` provides `plan` and `run`. Both consume this
same config. A registered release selector is not a free URL or command.
Use the [source delivery package contract](source-delivery.md) to batch
source decisions, shared implementation and receiving evidence under one
integration owner. The hosted input publisher discards only newly fetched
source cache files after their own release passes immutable verification;
existing files and unsuccessful attempts are retained.
Publication/failure receipts are retained even when another source fails, and
partial transfer remains a failed workflow outcome. Failed analysis bundles
are retained under
`gold/experiment-attempts/<experiment>/<analysis_id>/<manifest_sha256>/`;
they do not occupy a completed analysis identity or suppress a later retry.
Successful and all-held definition records use `gold/experiments/`; changed
input content, reviewed plan/code or applicable gate status creates a new
analysis identity. New invocations also bind the actual Python
implementation/version,
operating-system family/architecture, locked publisher project/uv environment
and trusted workflow bytes. Their retained environment must match the plan;
changed runtime or environment contracts cannot reuse an older output.
Historical bundles retain their original identity for read-only validation,
and cannot satisfy the current definition after this change. These bindings
cover the two existing engineering adapters; an actual scientific R/Bioconductor
environment and production commands require their own qualification. CI
retention is temporary;
completed preservation additionally requires the observed Hub read-back.

After the first actual loop, record an engineering **N2** interpretation:
which inputs and outputs were preserved, what failed, what remains held, and
whether the unchanged receivers reproduced their accepted behavior. Compare
nulls and failures as well as successful values. For a justified refinement,
version the reviewed parameters/source selection, retain the previous attempt
and its evidence, rerun the relevant comparison, and keep the complete planned
denominator. Do not revise a scientific N1 after seeing held outcomes. A new
scientific adapter requires its existing track's source, method and N0/N1
acceptance; successful transport cannot supply them. No journal submission or
N3 claim is selected by this engineering plan.

## 8 December — maximalist Bronze increment

[Source queue](../qualification/bronze-methylation-acquisition-2026-12-08.json)
selects six extra catalogue accessions and fourteen prior comparators for
bounded actual source qualification. New storage-only registered release
`2026-12-08-methylation-reference-leads` preserves source queue, three original
nonindividual EpiSignaLR BED software reference files, MIT licence and notice;
no patient/training data, raw arrays or sequence files. Exact byte pins and
source-specific rights/hosting before further original-file transfers. No new
scientific cell or automatic admission. Existing 16 historical releases
unchanged. [Cross-measurement
plan](../qualification/cross-measurement-integration-2026-12-08.md).

## Optional accelerator experiments (9 December)

[Execution profiles](execution-profiles.json) define CPU (existing default),
high-RAM CPU, CUDA and TPU **planning candidates**, with live Colab routes held.
They are intentionally not yet executable by `pipeline.json` or its current
consumers. Use the [dependency capability
decisions][dependency-decisions]
and [actual CPU
baseline](../qualification/accelerator-cpu-baseline-2026-12-09.json). Reuse the
central optional preflight and separate protected live-consumer contract; no
default accelerator, uncontrolled fallback/retry, paid allocation or cohort
transfer.

[dependency-decisions]: ../language-dependency-triage.md#9-december-2026--optional-accelerator-capability-and-execution-decisions

A future eligible comparison binds the profile bytes, workload code, exact
source/fixture/model/lock hashes, actual backend/device/precision and resource
measurements into the existing versioned experiment definition and attempt.
Freeze a CPU reference and scientific method before comparison. Separate
compilation, I/O, cold/warm compute, peak host/device/disk and attributable cost
(unknown is null). Record numerical discrepancies, negative/held results, actual
owned-runtime release, and source/disclosure limits. Reuse the existing evidence
envelope/diagram renderer and trusted publisher; only selected manifest-bound
aggregate/synthetic output artifacts may be published and read back. Do not
expand the existing input graph, add arbitrary executable inputs, or let
accelerator outputs trigger themselves. A new optional consumer or release
requires its existing owner's bounded implementation/review. The normalized
retrospective CPU receipt is a proposed retention object, not an observed new
Hub release.

## 11 December 2026 acquisition batch

The
[independent-stream source package][independent-source-package]
registers four releases: dataset-card/licence notices first, followed by V01
public clinical/aggregate originals, V02 animal originals and T06
existing-response originals. All use the existing exact-source allowlist,
no-redirect transfer, byte/hash validation, trusted-main publication and
immutable read-back. All new `consumer_stages` lists are empty: preservation
never runs a downloaded source script or admits a scientific analysis.
Independent stream readiness lives in Conductor; any future joint consumer must
name its linkage basis and shared frozen question.

[independent-source-package]: ../qualification/venomics-source-expansion-2026-12-11/README.md
