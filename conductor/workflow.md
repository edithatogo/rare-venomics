# Research operating procedure — Ponytail full

1. Read active track `spec.md` and `plan.md` and the [cross-stream capability
   crosswalk](capability-crosswalk.md); check repository state, issue/PR
   ownership and source truth. Identify the first actual consumer and concrete
   other-stream needs. Reuse or qualify the smallest shared capability at its
   existing owner just in time; record the decision in that track/PR, not a
   second scheduler. **Work within the currently authorised track; the owner has
   authorised continued implementation.**
2. Independently record public landing/download listings, actual
   transfer/content hash, research-use permission, redistribution/hosting
   conditions and institutional classification as separate statuses. Verify
   sample-level independence, tissue/platform, molecular diagnosis and assay
   controls before inference. Hold only the affected claim when a required gate
   is unresolved; public intake can proceed on affirmative source policy without
   private consent forms. Refer to `research/source-access-ethics.md`.
3. For **each analysis**, run and record N0/N1 *before execution* per
   [novelty/priority protocol](../research/novelty-priority-protocol.md):
   current published/early-online/preprint studies and new datasets, exact
   dataset or method overlap, clinical journal fit and justified priority.
   Freeze the scientific contrast, estimand, covariates, outcomes, negative
   controls, splits and provisional journal. A search not executed is a hold,
   not a negative finding.
4. Start with published validated methods and simplest baselines. Among suitable
   implementations use **Rust > Julia > Python > R**. Read the [candidate
   audit](../research/rust-candidate-audit.md); prefer existing CLIs/libraries
   and distinguish the runtime engine from its interface and test oracle.
5. Preserve stage-level scientific contracts
   (`research/backend-replacement-policy.md`). Compare exact inputs and
   algorithmic outputs, validate numerically, note resampling and leakage
   boundaries. A replacement must pass its scientific/consumer contract and have
   acceptable resource/deployment/maintenance cost. Rust is preferred for
   suitable new stages without a mandatory speed win. File-level Arrow/Parquet
   interchange is sufficient. Data QC failure blocks analyses, not merely
   triggers warnings.
6. **After each analysis** perform N2, rechecking intervening publications,
   datasets, methods and journal relevance; record
   replicate/reframe/combine/stop decision without revising the frozen protocol.
   Perform N3 immediately before submission or transfer. At both pre- and
   post-analysis gates assess retaining, removing or replacing dependencies
   using [Ponytail language triage](../research/language-dependency-triage.md);
   do not introduce a package without an identified consumer, scientific oracle
   and evidence. Record actual commands/checks and distinguish completed initial
   intake from future analysis.
7. Use one source of policy: `edithatogo/repository-standards`. Adopt GitHub
   shared defaults and templates only when applicable. No second competing
   Conductor installation.
8. Prefer free standard public GitHub-hosted runners for eligible workloads;
   require an actual revision-bound run of the intended workload on the selected
   route. Use an official self-hosted runner only for a documented exception
   (resources, actual target device, local-only access or approved restricted
   environment). Follow [execution route
   policy](../research/local-development.md). Retain all source/use,
   institutional, N0/N1 and scientific gates; no restricted clinical processing
   on public hosted jobs, untrusted PR execution on personal machines, emulator
   substitution, paid runner or unobserved success claim.
9. Before changing code and after each bounded increment, run
   `uv run --project tools/hf-release --frozen --python 3.15.2 python
   scripts/verify.py --deep`.
   Follow the [strict CI contract](../research/ci-plan.md) for initial tool
   installation, exact receipts, separate central privacy scanning and
   outstanding licence/provider/device gates. Missing or failed checks are not a
   pass. Preserve template patch/nonregression coverage policy and existing
   numerical tolerances.
10. Install the native pre-commit hook before the first implementation commit.
    Stage the complete candidate and let its central privacy/strict gates pass.
    A read-only hosted GitHub Actions replay may invoke the actual installed
    hook on a local commit of the exact current-base PR merge tree for an
    API-authored staging candidate. Require the observed hook/tree and current
    hosted checks before merge; this is not an owner-device receipt. Hugging
    Face is storage only. Follow [repository
    integration](../research/repository-integration.md): qualify and publish
    limma first, pin its actual commit in atlas, then run the receiving gate and
    atlas's own local/hosted checks. Keep one authoritative numerical
    specification and separate bounded receiving evidence.

## Current manifest-driven publication

The 8 December owner direction authorises the reviewed
input-to-analysis-to-output pipeline in [the executable
plan](../research/experiments/README.md), using the existing trusted
`publish-hf.yml` identity. Exact source manifests, current-main Strict CI,
immutable read-back, fixed repository-owned consumers and result-bound evidence
remain mandatory. Logical medallion storage and scientific admission remain
separate. This supersedes the one-shot-only scope below for explicitly
registered eligible inputs.

## Historical bounded public metadata publication

The owner authorised a one-shot GitHub-hosted exception for the exact previously
reviewed V01 metadata/aggregate release, following passing Strict CI on main.
Use [the activation
workflow](../.github/workflows/publish-v01-public-metadata.yml) and existing
publisher. The exact manifest is SHA-256 pinned; no source fetch, raw or patient
files, new Hub repository, or overwrite of a differing existing release.
Existing HF credentials are used only in the upload step. Read back every
selected object; lack of authentication/verification is a separate external
transfer hold, not scientific or owner-device acceptance. Future releases
require their own reviewed activation; keep the manual trusted runner route
unchanged.

**Technical consolidation, 10 December 2026:** the completed six-object V01
transfer has [received Trusted Publisher
evidence](../research/qualification/hf-trusted-publisher-2026-12-08/README.md).
The historical static-token activation file is now a manual route-information
entry; actual V01 publication uses the existing `publish-hf.yml` target
`hosted-v01` and release `2026-11-25-v01`, with the same fixed scope and
source/Strict/no-overwrite gates. The [assurance
plan](tracks/t00-assurance/plan.md#10-december--publication-trigger-remediation)
records the trigger consolidation and separate receiving requirements.
Historical authorisation and failed receipts remain unchanged.

## Medallion decision

**Approved:** logical Bronze (raw originals/rights/hash), Silver (qualified
observations and ontology maps), Gold (published analysis tables/results).
**Deferred:** a service-backed lakehouse, managed catalogues, orchestration,
Fabric/Databricks/Delta/Iceberg, platinum layer, data warehouse schemas until
materially needed.

Follow [hosting and resource decisions](../research/resources-hosting-reuse.md).
Reuse the existing Hugging Face estate registry and eligible MONDO/Orphadata
snapshots. Medallion promotion does not expand rights. The owner authorises the
minimal GitHub–HF integration. Publish the API catalogue and eligible artifacts
through a source-bound manifest. Record one artifact decision, reusing it for
identical bytes; do not add a second human sign-off, new author permission or
blanket ethics requirement unless an actual source or institutional condition
requires it. Rights do not expand through transformation. Source-linked Bronze
is sufficient; mirrored Bronze is optional and explicitly recorded.

## Publication boundaries

Check each journal's live aims, article categories, APC, indexing and policies
at submission; scope fit is not acceptance likelihood. Avoid splitting one
modest study into redundant publications.

Use the [experiment/publication
plan](../research/experiment-publication-plan.md). E0/E2/E3 form the initial
clinical bundle; E1 and backend comparisons ordinarily support it. E4–E6 are
conditional extensions or a combined later study, not an automatic paper per
track. If novelty overlaps, combine, reframe as justified replication, retain as
infrastructure or stop. Added ontologies, Rust ports and Enzyme alone do not
constitute clinical novelty.

## Current execution receipts

The [setup](../research/qualification/setup-receipt.md), [source
checks](../research/qualification/initial-source-receipt.md), [literature
map](../research/literature/README.md) and linked fork corpus replay record
initial work actually executed. The weekly literature watch is scheduled; no
custom crawler has been built. Use [task-level dependencies](dependencies.json):
selected-method qualification precedes its clinical consumer, while optional
ports remain separate.

## Track completion and archiving

The owner has chosen implement → review → archive. Once a bounded track passes
its declared exit criteria, record the source/input hashes, commands and
outcomes, independent Ponytail review and limitations, then move it to
`conductor/archive/<track_id>/`. Remove it from the active track list and link
it from `conductor/archive/README.md`. Do not archive a parent with unresolved
scientific/device tasks. A completed infrastructure track may explicitly leave
conditional owner-device qualification in the existing fallback milestone; it is
not a blanket prerequisite for eligible hosted work. Timing estimates use agent
batches; actual execution duration is recorded separately.

## PR delivery and test scope (4 December)

Default to one complete, bounded, main-targeted PR from current main. Combine
small tightly dependent changes into one reviewable receiving candidate when
that avoids redundant setup and CI. Separate unrelated paths and ownership;
only use a true stacked PR when a dependency requires an unmerged parent.
Do not merge a child into an intermediate parent and report it as delivered.
Record the intended receiving branch and base/head identities. For an active
native stack, receive its root into main first using GitHub's stack-aware
interface, observe automatic retargeting, then verify each child against the
new base. A connector that cannot operate an active stack must not bypass
branch protections or force-push a competing owner's branch. Preserve branch
ancestry and historical receipts; if a reviewed child was stranded in an
intermediate branch, recover only its exact changed paths on current main
and require fresh checks. Before closing a milestone confirm the changed
blobs exist on main and its receiving check passed, not merely PR merged status.

Prefer one atomic candidate commit, one merge-ready PR, and one current-base
native-hook qualification; do not reopen drafts or rerun successful exact-head
checks merely to repeat review. Where native auto-merge is available and all
required checks/reviews pass, use it for eligible independent PRs, otherwise
use the ordinary protected merge. Do not change repository approval policy,
force a merge or assume an unobserved stack-aware API. Existing specialised
scientific source and publication lanes remain separately scoped.

The [CI
contract](../research/ci-plan.md#4-december--conservative-change-aware-pr-verification-candidate)
adds a narrow planning-only PR mode; ordinary full verification remains the
default. Required checks and real coverage reports remain present on every PR.
Unknown, stacked or code changes receive the full suite. Record scope and
not-applicable checks and measure actual savings before broadening selection.

## Agentic panel review (8 December)

Apply the [agentic panel review procedure](../research/agentic-panel-review.md)
to future evaluations, including N0/N1, admission and N2/N3, using its
role-specific granular receipts and exact evidence. No mandatory
second-maintainer review, no claim of independent agents when only a role
simulation ran, and no weakening of required gates or responsible
investigator/ethics/clinical oversight. Preserve findings and verification on
the exact candidate.

## 8 December — adversarial panel v2

Use [agentic panel v2](../research/agentic-panel-review.md) for new evaluations,
including explicit red-team, devil's-advocate and attempted falsification
fields. Preserve v1 history, distinguish actual and simulated reviews, retain
dissent and unresolved gates. Broad source acquisition is not scientific
admission. Prefer existing eligible hosted and native execution.
