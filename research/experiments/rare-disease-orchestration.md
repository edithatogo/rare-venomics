# Rare-disease preprocessing and study orchestration

This manual entry point follows the existing Conductor experiments. It freezes
the reviewed inventory and dependency graph, prepares cohort-specific inputs,
and records eligible execution or explicit holds. It creates no scientific
admission, replaces no protocol, and publishes no datasets or results.

## Canonical study mapping

The owner confirmed this sequence on 18 December 2026 using the established
Conductor IDs. No new numbered study aliases are added:

| Canonical track | Existing experiment | Scientific boundary |
| --- | --- | --- |
| [T02 Kabuki][t02] | E2 within-study effects, then E3 transfer | GSE97362 discovery and GSE116300 replication under their frozen selected40 protocol |
| [T03 comparison][t03] | E4 cross-disease comparison | Prespecified Kabuki effects versus admitted Sotos/Weaver effects, preserving shared-control dependence |
| [T04 hierarchical][t04] | E5 calibrated transfer | Admitted E2/E4 effect and scaled-uncertainty tables, simple baselines and independent holdouts |

[E0/T01 source admission][experiments] supplies the relevant inputs. E1 is
optional technical support. E6/T05 expression integration is a separate
conditional extension. These are not three automatically separate publications:
the existing publication plan defines P1, P1 extended and conditional P2.

The [dependency graph][graph] remains the sole mutable milestone-readiness
record. The orchestration freeze is an immutable execution snapshot of that
graph, not a second readiness ledger. A completed source or method milestone
applies only to its documented cohort, method, source version
and analysis scope.

## Freeze before work

Bind the exact source revision, reviewed input inventory, source/distribution
decisions, selected manifests, method configuration and dependency graph by
digest. Record immutable Hub revisions where their receiving evidence exists.
An unverified release registration is not a file-receipt claim. Do not resolve
mutable `main` references again midway through an attempt.

The original whole-release receipt keeps its complete success or failure.
Separately typed cohort receipts verify each accession's complete registered
payload subset together with every shared release control. Shared controls
include unscoped retained review/intake records, NOTICE, the generated manifest
and the original provenance record with its full object list. A missing optional
EPIC archive therefore does not block independently verified Kabuki archives in
the same release. A failed shared control still holds every affected cohort.
The same rule separates required Sotos/Weaver files from unrelated payloads in
their shared release. No failed release is relabelled as complete.

The cohort inspector reuses the existing read-only transport and publisher
verification functions at the same immutable revision. Selected source archives
require verifiable LFS metadata, so the public planning lane
does not fetch them.
It retains the original whole-release receipt beside the scoped observations.
Narrowed receipts must match the chosen source revision; legacy
complete verified release receipts remain reusable under their
original exact manifest bindings.

Use [the existing arrival plan][pipeline], [source dispositions][sources] and
their registered release manifests. Keep missing files, unknown receiving
identities, held rights and failed checks visible. No ad hoc source acquisition,
alternate publisher or inference from a metadata-only record is introduced.

Derive each consuming track's input plan from that frozen graph and its exact
required cohort outputs. A changed inventory, method, source or graph starts a
new version and requires the applicable review; it must not reuse a prior pass
by name alone.

## Cohort preprocessing and reusable QC

Independent cohorts can run in parallel. Reuse the qualified source, archive,
native QC and design receivers, including their existing input and execution
guards. The cohort orchestration adapter exposes preparation and run operations;
it does not turn an unsupported platform or missing cohort admission into a
successful preprocessing result.

Version QC outputs using their exact input, source and method identities. Retain
the output inventory, sizes, hashes, exclusions, flags, attempts and clear
failure reasons. Reuse a version only after validating its complete expected
inventory and contents. A truncated, changed or failed
output is not a cache hit.
Successful assay processing still requires the applicable adjudication and
post-QC design checks before scientific use.

GSE218186 is an optional Kabuki EPIC extension. GSE191276 is an optional small
Sotos corroboration candidate with unresolved independence limits. ADNP
methylation/expression belongs to conditional E6. Their missing or held inputs
must not block the admitted HM450 Kabuki route. A missing required E4 input
holds E4 and its actual dependants, while unrelated work continues.

## Replay the accepted Kabuki benchmark first

The retained benchmark is the [selected40 CpG E2/E3 result][benchmark], governed
by the [unchanged first-analysis protocol][protocol]. It is not the public
regional/pathway qualification fixture.

- Discovery: GSE97362, 11 cases and 11 native controls.
- Replication: GSE116300, nine cases and nine native controls.
- Three models: sex/chip, sex/chip plus array row, and sex/chip plus row/column.
- Two observation families per model and cohort: complete observations and at
  least 80% valid observations in each arm; 12 inference cells in total.
- Protocol SHA-256:
  `86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417`.
- Original freeze: 10 December 2026 at 07:25:28 UTC.
- Accepted execution source: `fc490de0f6a4613c6054d0c229c7210fb85914f9`.

Replay must verify the retained private input and result
bytes, qualified runtime and exact admission/N1 bindings.
The historical primary replay matched both full
numerical tables, audit, session and both selected lists byte for byte. Retain
the original receiving bounds: absolute `1e-10` for fits and `1e-12` for
arithmetic. Do not invent a more permissive tolerance
after observing a mismatch.

The public benchmark receipt contains aggregate summaries and hashes. It does
not contain the original private M matrices, full per-CpG results or complete
admission contracts. Comparing those aggregate counts or running a synthetic
fixture cannot establish numerical benchmark replay. Missing retained materials
must produce a replay hold with the missing prerequisite identified.

Preserve the six-cell discovery gate before replication, frozen selections,
full-family multiplicity and all empty selections. The primary complete-family
result has 283 selected discovery CpGs, 280 eligible in replication and 267
matching directions; both position-adjusted discovery models select none.
Those counts are comparison targets, not success thresholds or new evidence of
clinical validity. The accepted disposition remains a reproducibility benchmark.

## Ordered execution and current holds

After the replay requirement, evaluate the existing track dependencies in order.
Each track receives a versioned input plan and a completed, held, failed or
dry-run outcome. Required input, provenance, design, independence or numerical
check failures stop that track with a specific reason; they do not admit a
reduced analysis implicitly. Dependent tracks retain their upstream reason.
Both the selected40 replay gate and each study's input gate use the separately
verified cohort arrivals, so an optional-only payload fault cannot regain global
blocking force later in the workflow.

At the reviewed 18 December source snapshot, `T02.ready` is complete, but
`T02.results` remains `in_progress` for broader regional/pathway and P1 work.
`T03.results` is planned and requires `T02.results` plus the selected backend.
`T04.results` is conditional and requires `T03.results`. These are observations
of the graph, not statuses maintained here. A new run uses its frozen graph.

A successful CpG replay does not complete broader T02 or enable E4 by itself.
E4 additionally requires its own cohort admission, independent/control-overlap
evidence, justified margins, fixed outcome family and N1. E5 requires admitted
effect/SE tables and frozen leakage-safe evaluation. Existing T03/T04 synthetic
qualification and admitted-bundle checks are not empirical study execution.

## Manual entry point and execution boundaries

The `rare-disease-orchestration.yml` workflow has one manual entry point. Its
default public hosted mode is a dry run: freeze, validate,
plan and report holds.
It does not download private inputs, fit patient-derived effects or publish.

The current hosted-only direction has no approved public-runner route for the
retained private benchmark. The compatibility choice `execute-private` now
records `approved_hosted_private_route_unavailable` in the existing benchmark,
preprocessing and study-plan outputs, then exits with code 2. It never loads
the private inventory or invokes a private adapter in GitHub Actions. The
workflow has no device queue or private-path inputs; it retains the public
plan, checksum manifest and summary index even when the request is held.
Default `dry-run` behavior remains unchanged.

The original private receivers, source/runtime checks, admission/N1 contracts
and public-hosted rejection remain intact for retained evidence. Their presence
does not authorise a current private execution environment. Exact-source
invented-input runtime qualification can use the existing
[`native-reference.yml`](../../.github/workflows/native-reference.yml);
it does not replay the patient-derived result or establish owner-device
acceptance. An approved execution route and independently received
runtime/layout are still required for a fresh numerical replay.

The December RAW-only [catalogue amendment](../qualification/bronze-backup-reconciliation-2026-12-19/catalogue-metabolights-raw-receiving.json)
bound two MTBLS9306 releases and fourteen original MTBLS5430 groups.
It retained the 11 accessions, 20 observed file identities and 12 study
definitions. The 224 RAW originals have separate hosted measurements.
PXD016503 remained unselected in that edition after its incomplete attempt.

The command below follows the exact catalogue and checksum selected by the
public planning workflow. A [storage-only registration](source-delivery.md#preparing-a-storage-only-registration-for-review)
requires a new catalogue binding and publisher review of the exact plan,
study registry and catalogue together. Preserve the earlier editions and
their observation dates. A storage change grants no scientific admission
or whole-source completeness.

Public planning records retain failed, pending and excluded attempts.
A copy recovered from the Hub must match the dry run's pinned parent and
its provider exclusion. Recovery preserves the files while provider
verification remains open. Any exclusion keeps coverage incomplete.

The parent CLI is `scripts/studies_orchestrator.py`. The QC and benchmark
modules expose fixed Python APIs and do not have standalone command interfaces.
No executable command is accepted from an input inventory. To inspect the
registered immutable releases, then freeze and evaluate the existing graph:

```sh
catalogue=research/qualification/bronze-backup-reconciliation-2026-12-19
catalogue_sha=6285f70b77a67b02d34275e12c1c0cddafdf91c298f6ab0bca867a539c8092eb
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/studies_orchestrator.py inventory --out /tmp/rd-inventory.json
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/studies_orchestrator.py run --hub-inventory /tmp/rd-inventory.json \
  --catalogue "$catalogue/reconciliation-metabolights-raw.json" \
  --catalogue-sha256 "$catalogue_sha" \
  --out /tmp/rd-dry-run
```

Use a fresh output path for every attempt. `run` defaults to `dry-run` and
reports a successful plan separately from held scientific work. In Actions,
`--mode execute-private` returns the explicit hosted-route hold before reading
private locators. It still validates the public inventory and frozen source
bindings; it grants no scientific, device or publication acceptance.

The historical private contract requires an independently pinned private
inventory and the exact `--frozen-inventory` with its independently passed
`--frozen-inventory-sha256`. The fields below document that retained contract,
not a currently enabled device workflow. No CLI environment variable or
runner label supplies the missing execution approval.

The private inventory has `schema_version: 1`, optional `qc` and `benchmark`
sections. QC binds `manifest: {path, sha256}`, an absolute `archives` directory
and the qualified `rscript` path. `benchmark: {path, sha256}` locates the
separately reviewed retained-benchmark inventory described by
`kabuki_benchmark_replay.py`. An absent section is held. This locator cannot
replace the original admission, N1, independent receiving or runtime evidence.

Each retained model additionally locates `discovery_execution` and
`replication_execution` as `{path, sha256}` records. These are the outer
private-driver executions pinned by the accepted completion record. Their
wrapper hashes then bind `receipt.local.json` and the native outputs; the
outer execution hash must never be substituted for the wrapper hash. Exact
session information is compared alongside the full result families.

The retained-benchmark inventory keeps `schema_version: 1`. Each model may
also supply `transfer_review: {path, sha256}`. Use that locator for recovered
accepted evidence: the immutable completion pins the independent review,
which pins the exact producer receipt. The review summaries must equal the
completion summaries; fresh producer summaries must equal the retained
producer summaries. Their last-bit arithmetic representations can differ.
This adds no tolerance and preserves the review's original arithmetic bound.
Without this locator, the existing exact producer-to-completion summary gate
still applies. Portable receiving copies and rechecks the original review
bytes, and every full transfer table must still reproduce exactly.

The [catalogue and graph increment][graph-increment] supplies the reviewed
inventory digest, separate evidence graph, canonical design exports and
immutable output manifest. Its finalizer receives the existing scheduler's
output, then builds a derived index outside that run. A private public-status
projection contains no private numerical tables and cannot certify unseen
native results or graph-driven scientific admission.

The retained private replay implementation seals its native files in the common
`rare_disease_run` manifest, using the `private-replay` mode. It preserves
complete and partial attempts, original accepted admission/N1 records, all
models and observation families, session and resource evidence, and immutable
file hashes. Its separate private index stays below ignored `data/silver`.
A passed replay requires full output receiving; a returned status alone cannot
pass the benchmark gate. The public projection includes only receipt and
manifest hashes and fixed status fields.

Private receiving reconstructs the accepted execution-to-file chain and every
transfer table using the existing transfer implementation. It checks full
families, feature counts and resource records again during portable readback.
The preparation graph remains context; historical accepted inference retains
`execution_graph_revision: null`. Reproducing that benchmark supplies no new
cross-disease admission. Private manifests are rejected by the public release
allowlist even when a caller supplies a release approval document.

For a retained private run on an approved local checkout, use the same verifier
and index commands with an explicit private root:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/rare_disease_batch.py verify \
  --run /approved/checkout/data/silver/attempt/benchmark \
  --private-root /approved/checkout
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/rare_disease_batch.py index \
  --run /approved/checkout/data/silver/attempt/benchmark \
  --output /approved/checkout/data/silver/indexes/benchmark.json \
  --private-root /approved/checkout
```

These commands validate retained evidence; they do not execute native fits.
Original source matrices remain in files outside the graph and are referenced
by their recorded hashes. The native-output directory and manifest remain
immutable; rebuilding the separate index cannot rewrite them.

The shared typed graph and design consumer are supplied by
[the study evidence component](../study-evidence/README.md). The orchestration
adapter binds its 12 projections to the canonical stage IDs and freezes all
graph source/projection-plan inputs. Public assay records remain distinct from
admitted biological units. The version 2 adapter rejects historical version 1
envelopes explicitly; retain those runs with their recorded verifier and use a
separate index for the new versioned outputs.

Source-reported recruitment is represented by the shared graph's biological
unit and evidence-backed independent-unit/source-file links. It never invents
participant or specimen identities. Duplicate units and uncertain links remain
held, and private graph classification does not issue scientific admission.
The former flat declaration fields are not translated into typed approval.
Restricted graph inputs remain behind the existing execution-route and private
output guards.

The historical private cache contract uses ignored `data/silver` and revalidates
complete outputs against unchanged inputs, source and runtime. That contract
creates no local-retention exception to the current hosted-only direction.
Actions artifacts contain temporary public status evidence and are never a
private cache. A held private request exits nonzero; consult the benchmark and
each retained `T02`, `T03` and `T04` reason list.

Publication remains outside this workflow. Any later approved public release
uses the existing reviewed manifest and trusted `publish-hf.yml` publisher.
No milestone promotion, manuscript submission or scientific acceptance follows
from orchestration or a green engineering check.

[t02]: ../../conductor/tracks/t02-kabuki/index.md
[t03]: ../../conductor/tracks/t03-comparison/index.md
[t04]: ../../conductor/tracks/t04-hierarchical/index.md
[experiments]: ../experiment-publication-plan.md
[graph]: ../../conductor/dependencies.json
[pipeline]: pipeline.json
[sources]: source-dispositions.json
[graph-increment]: ../qualification/study-pipeline-2026-12-18/README.md
[benchmark]: ../qualification/kabuki-cpg-completion-2026-12-10.json
[protocol]: ../qualification/first-science-2026-12-10/protocol.md

## Public bundle admission

The existing `admitted-bundle-check` command validates public bundle metadata.
It requires a 64-character hexadecimal SHA-256 protocol digest and non-empty
native-control identity lists. Missing or empty identities fail even when a
shared-control guard is declared. This check does not verify protocol contents,
establish biological independence, qualify covariance or freeze N1. Empirical
E4/E5 execution still requires reviewed cohort admission, the frozen analysis
family, justified margins, actual covariance and uncertainty, and independent
splits. Passing this metadata check does not promote either study or authorise
publication.
