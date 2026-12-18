# Rare-disease inventory, graph and batch preparation

18 December 2026. Work package `WP-RD-ORCHESTRATION-01`, continuing PR383
through received PR390 and its private-output continuation after the original
orchestration and graph contributions merged.

This increment freezes a reviewed public inventory, derives a versioned
source graph and study-design reports, and retains checksummed dry-run outputs.
It implements preparation and receiving checks. It does not claim fresh raw
preprocessing, scientific fits, scientific admission or publication from that
public entry point.

The [catalogue reconciliation](../methylation-catalogue-2026-12-18/README.md)
reports actual immutable Hub file identities and measurement classes.
The [landing audit](landing-audit.md) records the README now received through
PR382 and the superseded local contribution. The [review](review.json) and
[validation](validation.json) retain the bounded engineering evidence.

## Existing components retained

The implementation extends the repository's current source and execution
contracts. It reuses the catalogue/source register, release manifests,
`experiment_pipeline.py` strict JSON/path/hash helpers, the shared typed
evidence graph and exact-rank design consumer, and the registered experiment
definitions. Native private
work remains with `cohort_native_qc.py`, `cohort_inference.py` and
`cohort_transfer.py`. Reviewed release selections produce the existing
`tools/hf-release/publisher.py` manifest format.

During this work, the parallel orchestration task supplied PR383. This
increment extends its existing `studies_orchestrator.py`, private cohort QC
and retained replay adapters. The unpublished second workflow and package
were retired. The original PR383 evidence remains historical, and the
combined candidate requires fresh qualification.

The parallel graph contribution in PR386 is now the shared implementation.
Its `study_evidence_graph.py`, `study_graph_sources.py` and `study_design.py`
remain unchanged from the adopted upstream revision. The current projection
plan changes only its source revision and corrected pipeline-manifest evidence
pin; its study definitions, cohorts and factors remain unchanged.
`rare_disease_graph.py` is a catalogue/Conductor compatibility
adapter, not a second graph or design engine. PR386 and PR390 are received on
main. PR390 merged at `a9d60ef11a0f006bcd946cdc6aff67c31f650e24` with the
reviewed tree and passing receiving Strict CI. Historical validation below
predates this consolidation; the private-output continuation requires its own
current-base native and hosted checks. The current
adoption, checks and limits are recorded in [consolidation](consolidation.json).

There is no second publisher, autonomous scheduler, inferred participant
matcher or replacement scientific-readiness register.

## Private-output continuation

The common manifest now receives private accepted-benchmark output files as
well as public preparation bundles. Complete and failed attempts retain their
original receipts, contracts and every ordinary output file. The private mode
requires full model/role/family coverage, unchanged accepted numerical bytes,
reconstructed transfer tables and native metadata checks. It preserves estimates
and uncertainty as file references and supports clean readback after the original
absolute source locations are unavailable. This receipt does not confer new
scientific admission or permission to publish private results. Every valid sealed
attempt, including failed receiving, enters the separate private index. The
[current continuation receipt](private-output-receiving.json) records the actual
independent controls, repaired findings and remaining acceptance gates.

A separate [immutable release correction](immutable-release-receiving.json)
restores the current Git registration to the original already-published source
contract manifest. It preserves current repaired code and the unchanged Hub
objects. The [catalogue source receiving](catalogue-source-receiving.json)
records a new reconciliation against that source revision. Original catalogue
observations, earlier output bundles and failure receipts remain unchanged.
Old graph bundles require their recorded source checkout and verifier; a later
pipeline source revision does not silently rebind them.

## Canonical study sequence

The owner clarified the requested sequence in the parallel orchestration
discussion on 18 December: use the existing Conductor IDs, without adding
numbered study aliases. The graph binds the current pipeline and each
protocol's exact bytes before deriving these definitions.

| Position | Existing definition | Boundary |
| --- | --- | --- |
| Prerequisite | E0 / T01 | Source, sample eligibility and admission |
| First | E2 and E3 / T02 | Kabuki discovery and independent transfer |
| Second | E4 / T03 | Conditional Sotos-Weaver comparison |
| Third | E5 / T04 | Conditional information sharing and uncertainty |
| Optional | E6 / T05 | Conditional methylation-expression integration |

The existing publication bundles remain P1 = E0/E2/E3, P1 extended with E4,
and conditional P2 = E4/E5 with E6 optional. These are publication groupings,
not new executable protocols. All milestone readiness remains governed by
`conductor/dependencies.json`.

## Inventory and graph

The [current catalogue](reconciliation-current.json) has SHA-256
`90e52d956069a4810d9e7ee70177cc57301d75eeb02b237574e37075859532e9`.
Its source bindings resolve to commit
`7637eb6a44b102c1d8f4237610a2a9f027889f42`. The original catalogue remains
unchanged at SHA-256
`0571e78b725aa2bceb70bc622b15573977e4af2d190df5f0ffd897c24720aa25`.
Both bind Hub revision
`4cdaf92ff3c20d8e1145cb48c9a365aba1511623` of
`edithatogo/rare-omics-atlas`. All 20 selected objects across 11 accessions
match the retained manifest sizes and immutable LFS hashes. The original audit
used fresh small-metadata readback. The current source-bound catalogue replays
that retained observation offline after the published-manifest correction; it
does not claim a new network observation or molecular-payload download. The
intake still proposes 20 exact skips and zero copies.

The typed public graph contains 612 nodes and 625 links: 588 assay records,
eight cohorts and 16 immutable file references. Thirteen measurement-file
references match the corresponding reconciled catalogue objects by repository,
path, checksum and size. Three other references are catalogue metadata.
Seven additional reconciled objects remain contextual catalogue records.
The adapter retains all 20 catalogue objects and both immutable Hub revisions.

Assay records do not establish independent participants. Public data supplies
no admitted participant rows. Large matrices remain external files. The shared
graph supports evidenced participant, family, specimen, assay, tissue, platform,
batch, QC and rights relationships; private material stays under its existing
guarded route and does not receive scientific admission through classification.
The former flat sample-declaration API now fails explicitly. It cannot turn a
declaration into an approved typed private graph.

The compatibility envelope is version 2. Earlier version 1 run directories
remain immutable historical evidence and require their recorded verifier.
They are not silently converted or included in the new version 2 batch index.
All 19 graph source/projection-plan inputs are frozen alongside code and the
catalogue, so a later source or plan change cannot pass as the same run.

Explicit evidence is required for a link. Unknown identities stay unknown;
prohibited identifiers are not copied into the graph. Repeated participants,
specimens or families cannot inflate an independent-row design. Independence
checks are scoped to the actual comparison so an unused optional cohort
cannot invalidate an otherwise eligible primary cohort.

For each registered stage the adapter writes:

- an eligible-sample table and exclusions with reasons;
- the existing requested contrasts;
- generated design matrices where a frozen design is registered;
- exact-rank, residual-degree-of-freedom and contrast-estimability checks;
- missing factor combinations and the reasons for any held design.

The shared plan provides 12 projections grouped under E2, E3, E4, E5 and E6.
All public projections remain held for absent approved row-level identity,
clinical group, QC, batch or fixed factor-level information. The adapter uses
the shared projector and design consumer to check E3 independence across the
actual discovery/replication scope. Cohort-by-cohort eligibility cannot hide
shared biological units. Unused optional cohorts stay outside that scope.
E0 remains a preparation prerequisite without a sample-design projection.
The implementation never invents a matrix, covariate, contrast or estimator
to make a planned comparison appear ready.

## Manual dry run

The sole entry point is
`.github/workflows/rare-disease-orchestration.yml`. It is manually dispatched
on the trusted repository's main branch and defaults to a public dry run.
It has no Hub write credentials or publication step. The reviewed catalogue
digest is literal in the workflow. Its separately selected private mode
requires exact-main Strict CI and the existing approved execution route.

The existing scheduler freezes the inventory, constructs the separate
evidence graph, generates design exports, and visits the canonical stages
in order. In private mode, its selected40 preflight precedes two cohort QC
workers, each with a versioned cache and fresh hash/size receiving. Each cohort
retains its own outcome. An unavailable optional cohort is not a global
failure. QC execution is still pending adjudication and candidate receiving.

The Conductor milestone snapshot remains separate from the evidence graph.
The catalogue and Hub inspector bind exact repository/path/hash/size identities
while retaining their respective immutable revisions. In particular, an older
registered reuse revision can refer to the same exact approved object.

The batch finalizer seals the existing scheduler's output; it does not run a
second scheduling loop. Finalization has its own workflow step so a held
private attempt can retain its public status manifest after a nonzero exit.

Run the same public preparation locally from the repository root:

```sh
rd_dir=research/qualification/study-pipeline-2026-12-18
rd_sha=90e52d956069a4810d9e7ee70177cc57301d75eeb02b237574e37075859532e9
rd_inventory=/tmp/rd-current-inventory.json
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/studies_orchestrator.py inventory --out "$rd_inventory"
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/studies_orchestrator.py run --mode dry-run \
  --hub-inventory "$rd_inventory" \
  --catalogue "$rd_dir/reconciliation-current.json" \
  --catalogue-sha256 "$rd_sha" \
  --out artifacts/rare-disease-batch/runs/example-01

uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/rare_disease_batch.py finalize \
  --run artifacts/rare-disease-batch/runs/example-01 --run-id example-01

uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/rare_disease_batch.py verify \
  --run artifacts/rare-disease-batch/runs/example-01

uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/rare_disease_batch.py index \
  --run artifacts/rare-disease-batch/runs/example-01 \
  --output artifacts/rare-disease-batch/summary-index.json
```

Use a new run ID and directory for every attempt. Existing run files cannot
be overwritten. Incomplete attempts may be retained for diagnosis; they
cannot pass receiving checks or enter the summary index as completed runs.

## Benchmark boundary

The public benchmark gate verifies the accepted completion record at
`research/qualification/kabuki-cpg-completion-2026-12-10.json`, whose SHA-256 is
`ac79f9c9486bad98ccb956e7e3f1f68529e8ae8dfb6118cfccede987ade6fa89`.
It retains the accepted source revision, protocol identity and original
six-file equality-receipt identity.

A public aggregate-count comparison is insufficient for a fresh replay.
The gate therefore remains held in the public dry run. Private restoration,
exact runtime qualification, actual native replay, retained numerical-file
comparison and independent receiving are separate evidence. A successful
storage readback of old files does not satisfy the computational replay gate.
Cross-disease inference remains disabled until the applicable native evidence
and each study's own design/admission checks have been received.

The replay adapter's accepted receipt chain is now completion record to outer
execution record to native wrapper to full output hashes. The new review
found and repaired confusion between the first two execution-record layers.
Session information is also part of the exact retained comparison. A primary
six-file replay does not satisfy the complete three-model, 12-cell benchmark.
Original admission/N1 pins remain required: a technically relocated successor
record cannot silently relabel a retained original result.

## Output contract and publication boundary

Every completed run has one `output-manifest.json`. It records the input
inventory identity, graph revision, study definitions and contrasts, code
commit/tree and content hashes, environment/lockfile identities, cohort QC
dispositions, exclusions, study outcomes, estimates and uncertainty. For this
dry-run adapter estimates and uncertainty are empty, and every study remains
ineligible for batch inference. The manifest says exactly which preparation
steps ran and whether raw preprocessing or fitting occurred. A private-mode
public projection instead records `mode: private-status`: native execution
flags remain null because full private results are not embedded. Its separate
QC and benchmark status receipts identify the private evidence that governs
those claims. The public manifest does not certify unseen numerical results.

Fresh parallel QC and benchmark replay are separate branches. Replay consumes
retained admitted M matrices and frozen designs, not newly produced QC output.
Neither branch is described as inference generated by the public assay graph.
Full private results and their existing receivers remain under
the private data route, outside public Actions artifacts.

The manifest inventories every retained file's relative path, size and
SHA-256. Verification reopens every file, checks inventory completeness,
rejects added/missing/modified objects, and cross-checks graph/input and
study/result identities. Linked paths, traversal, duplicate entries and false
scientific-execution claims fail receiving. The separately rebuildable
summary index records immutable manifest identities; it does not replace or
modify per-run outputs.

`stage-approved` accepts an exact-file review bound to the run-manifest hash,
the fixed approved Hub repository, each selected file hash and its stated
redistribution basis. It creates only an existing-format publisher manifest
outside the immutable run. This step neither supplies an approval nor uploads
anything. Actual publication remains with the existing trusted publisher and
its review/execution requirements. No deliverable has been published through
this increment.

## Acceptance limits

Focused tests and separate-agent review qualify this implementation boundary.
They do not replace the full native hook, hosted current-base verification,
receiving-main observation, native cohort acceptance or scientific review.
The work package stays active. Wiring the private preprocessing and replay
adapters does not mean those executions passed. Actual study execution is not
complete merely because its preparation report exists.

The catalogue retains source-specific rights and research-use holds.
ADNP's platform-reference archive is not promoted to raw measurements.
Venomics work is limited to checking existing labels; this increment acquires
or mirrors no additional venom-specific dataset.
