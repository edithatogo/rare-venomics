# Source delivery packages

The source-preservation programme uses the existing T01/T08/T09 and V01 owners,
[registered input plan](pipeline.json), [source
dispositions](source-dispositions.json) and [Conductor readiness
graph](../../conductor/dependencies.json). A delivery package groups closely
related source decisions, implementation and receiving evidence into one
main-targeted PR. It is not a new scientific track, scheduler or readiness
register.

## Package contract

Before implementation, the integration owner records the intended receiving
branch, current base, existing issue/track, exact selected source objects and
the paths each contributor owns. Independent source acquisition and review can
proceed concurrently. One integration owner writes shared manifests,
`pipeline.json`, source dispositions and dependency descriptions. Refresh the
ownership inventory before integrating another contributor's work; a changed
open PR is evidence to reconcile, not permission to overwrite it.

Each selected object needs its original provider identifier and exact source
URL, observed size and SHA-256, source-specific research-use and redistribution
basis, attribution, destination and actual consumer or storage-only scope. Reuse
already preserved bytes. A SuperSeries or second catalogue representation does
not create another independent dataset. Platform-only reference archives do not
satisfy a measurement-data request. Preserve excluded and source-linked
dispositions alongside selected objects.

A package includes the following in one reviewable candidate:

- Exact input manifests and notices, with the existing publisher's source
  allowlist extended only for the selected objects when necessary.
- Small shared implementation changes justified by those inputs, and tests of
  their actual failure boundaries.
- Source acquisition and independent review receipts, with unobserved steps
  explicitly retained as pending.
- Reconciliation with the existing issue/track and any superseded candidate,
  preserving unique evidence and original failure records.

Default to one PR per complete package. Do not create one PR per file or per
download wave solely to work around retained temporary files. Separate work when
scientific admission, numerical ownership, distribution conditions or unrelated
implementation paths require it. Published manifests and historical receipts
remain immutable. Actual receiving evidence can follow the integration once the
protected main and publisher runs exist; never pre-fill those outcomes.

## Existing source families

These are batching boundaries for the established source queue, not promises to
download every listed resource or additional admission requirements.

### Already qualified large originals and public aggregates

**Existing owner and selected work:** T09 transfer; T01 source ownership; V01
AIHW aggregates

**Boundary:** Complete registered GSE132181 originals and reviewed AIHW
projection through the existing publisher. Preserve the separately owned QC
receiving work.

### Remaining rare-disease processed originals

**Existing owner and selected work:** T01/T05 with T08 acquisition and T09
preservation

**Boundary:** Select exact useful GEO files after provider and byte
qualification; retain Superseries, reference-only, metadata-only and
legacy-rights exceptions.

### Developmental and multiomics references

**Existing owner and selected work:** T01/T05/T07

**Boundary:** Reuse acquired reference originals; retain repeated observations,
technical pairing and tissue/platform differences. No automatic pooling or new
cohort inference.

### Clinical toxinology sources

**Existing owner and selected work:** V01 with shared T08/T09 transport

**Boundary:** Record acquired eAtlas source bytes separately from event QC and
private processing. Publish only the reviewed public aggregate/metadata
selections.

### Human pharmacogenomic references

**Existing owner and selected work:** T06 with T08/T09

**Boundary:** Reuse the preserved CPIC originals and versioned references. Add
only a qualified source needed by the existing reference consumer; retain
unresolved source terms.

The Kabuki clinical critical path remains with T01/T07/T02. Broader source
preservation must not become a prerequisite for final assay adjudication,
production-method qualification, protocol freeze or cohort admission.

## How a new approval reaches Bronze

In the same review, add the exact release and manifest hash to
[the registered plan](pipeline.json) and its matching disposition to
[`disposition_index.additional_releases`](../registries/dataset-backup-inventory.json).
Specify `mode` on every entry. Use `publish` without a revision for approved
new bytes or `reuse` with the full, nonzero Hub commit for existing bytes.
Record the object count and the number of paths under `bronze/`. Keep the
historical dispositions intact. A storage-only approval uses an empty
`consumer_stages` list. A search hit, a manifest on disk or an issue decision
alone leaves the publisher selection unchanged.

Check the files that depend on the new registration. The current
[study catalogue](../study-evidence/studies.json) records the SHA-256 of
the plan and other sources. Update each changed current record, including
the plan. Review the changes before updating `STUDY_PLAN_SHA256` in the
[GraphRAG reader](../../scripts/layered_hybrid_graphrag.py) to match the
catalogue. Keep historical snapshots and their original checksums intact.

Refresh the matching evidence in the active work packages. T09 records
the plan, inventory, study catalogue and reader. T08 also records the
reader. Check the actual paths on the receiving branch for any additional
references. Run the [deep checks](../../AGENTS.md#verify-and-receive)
before and after the change. A changed input invalidates derived results
that depend on it. Preserve the earlier receipts and verify the new outputs.

### Preparing a storage-only registration for review

For a reviewed new Bronze release, run the following from the repository root.
Use the ID and manifest SHA-256 from the source review. Repeat `--add` in the
desired order to prepare a batch. Each approval must cover redistribution of
the entire manifest, including metadata, support files and originals, to
the public dataset `edithatogo/rare-omics-atlas`. Keep participant values
and other restricted material out of the public route.

```sh
review_file="$(mktemp)"
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bronze_registration.py \
  --add "$release_id" "$manifest_sha256" "$owner_milestone" > "$review_file" &&
  git apply --check "$review_file"
```

The command prints a proposed diff. It reads the named manifests and current
controls offline. It never writes the checkout, fetches payloads or calls
the Hub. A declaration of `release_registered: true` or
`preparation_status: source_qualified_awaiting_publication` makes the
manifest eligible for this check. Only a completed source review authorises
the proposal. Check for changed terms, withdrawn decisions and disclosure
risks again before integration. The profile's `pending_review` field records
preparation status. The protected review must precede merging the proposed
publisher allowlist entry. Use the existing storage owner (`T09.hf_publication`,
`T09.complete_dataset_backup`, `V01.source_metadata` or
`V02.animal_evidence`). Reuse of existing bytes, nonempty consumer lists,
source-specific acquisition rules or different owner scopes need their
existing review path.

The study selector also checks object accessions. The command refuses a
manifest that shares an accession with an active study role, even when its
consumer list is empty. Review those changes with the study owner.
The study planner reads every registered manifest before it selects
objects. Each manifest and the resulting plan must fit its 4 MiB limit.
The publisher checks the 2 MiB inventory limit for input provenance and
output manifests before uploading them. These bounds apply to JSON
records. Source archives have separate checks.

Give each download its own cache file. Check directory names as well as
file names across the old and proposed manifests. References to one local
source must agree on the exact path, byte count and SHA-256. The publisher
verifies the actual bytes separately. Its historical GitHub repository URL
must still resolve to the current source repository and revision.

Inspect the diff alongside the approved release files. Include them in
the same review. Check the object and disposition counts and every changed
digest. Review the versioned planning catalogue, its receipt and the new
publisher allowlist entry together. The observation, cohort file identities
and study definitions must stay unchanged. The planning workflow and its
documented command must select the same catalogue by path and hash. Retain
the previous versions to verify older runs. Run the full before and after
checks and confirm the publication and inventory receipts on main.
A generated proposal grants no publication or scientific permission.

### Receiving the approved registration

The standard publisher reads the whole plan on eligible pushes to main and
on its six-hour schedule. It requires passing Strict checks for the current
main revision. No manual dispatch is needed. A publish entry can add verified
bytes. A reuse entry checks its pinned revision. The separate hosted archive
selection remains limited to its reviewed preservation releases.

The catalogue and assurance jobs pass the uploaded artifact ID, name and
SHA-256 to each receiver. The receiver checks the repository, main revision,
workflow run and producer attempt before downloading by ID. An expired ZIP
or a digest mismatch stops the handoff. A retry of failed jobs may use an
earlier successful producer attempt from the same run.

Check the publication and inventory receipts for the new release ID, then
check the reconciliation against the reviewed dispositions. If a run stops
early, the next eligible run checks existing bytes before adding anything.
A verified release establishes only the registered transfer. The source
inventory, disclosure review and scientific admission remain separate.

Before enabling automatic merge, check for queued or running
[discovery intake jobs](../../.github/workflows/reusable-discovery-intake.yml)
that require the current main revision. Each job checks its revision when
it starts. Coordinate the merge with the intake owner while those jobs run.
If main advances, keep the original receipts and failures. Compare the
source contract and inputs against current main before any new dispatch.
A rerun of the old revision still uses its original commit.

The four manual Bronze intake jobs check the requested revision before
tool setup. If a check fails, the log names the first failed comparison.
A failed Git command takes precedence over any text it returned.

| Diagnostic | What to check |
| --- | --- |
| `request_format` | The workflow did not supply a full revision. |
| `checkout_lookup` | Git could not read HEAD. |
| `main_lookup` | Git could not read the remote main ref. |
| `checkout_format` | HEAD lacks a full revision. |
| `main_format` | Expected one full revision and the exact main ref. |
| `checkout_mismatch` | HEAD differs. The job stops before reading main. |
| `main_mismatch` | HEAD matches the request, but remote main differs. |

These messages contain no Git output. They explain only that attempt.
An older failure without a diagnostic remains unresolved. Keep the
source checks inside each receiver even after a successful start.

## Serial publication within a package

Use `publish-inputs` in the existing `publish-hf.yml` trusted identity. The
publisher processes registered releases serially, verifies already present
objects at immutable Hub revisions, and requires the measured free space for
each release's missing source objects plus its existing reserve. Independent
source qualification does not imply concurrent writes to the Hub parent.

`--discard-verified-source-cache` is an explicit option for a run-owned cache.
The hosted pipeline opts in. A downloaded source is eligible for removal only
when this invocation created it and its entire release has passed immutable
remote verification. Matching pre-existing files, dry-run inputs and files from
failed uploads or failed read-back remain. A changed, missing, nonregular or
replaced cache file is not removed. Cleanup outcomes and removed file bytes are
reported separately from the remote publication result; the next release must
still pass its measured disk check. Do not infer throughput or total disk fit
from object-size arithmetic or unit tests.

For the reviewed MetaboLights RAW originals, the input publisher matches
each missing object against the original study index and release approval.
It uses the [public study reader](../../scripts/bronze_study_check.py) and
[transfer code](../../scripts/acquisition_batch.py) with the existing per-file
recovery limits of 1,200 seconds and 12 retries. At most two source files
are read at once. Only the current attempt's private temporary prefix may
be continued. A response must supply the exact requested remainder at the
same address or restart the entire file. Check the final size and SHA-256
before promoting the file into the cache. A wrong hash ends the attempt.

Each free reader takes the next file in manifest order. After the first
observed failure, assign no more files for that release. Finish the other
active read and account for its cache entry. A failure prevents the release
from being published, even if other files passed verification. The verified
files stay in that job's cache. A forced stop can still lose the current
release's in-memory counts. Each saved release records transfer attempts
and byte counts in manifest order.
The next hosted job starts with an empty cache. Already verified Hub objects
remain subject to the usual immutable checks. All release commits are serial.

A [scheduling comparison][source-reader-check] replays the 105 measured
single-file recovery steps in their original groups. The remaining 59 files
shared jobs and have no individual duration. The model excludes contention,
upload and recovery from new failures. It grants no transfer credit.

[source-reader-check]: ../qualification/silver-object-keys-2026-12-27/bounded-readers.json

For the registered upload, the fourteen reviewed MTBLS5430 preservation
groups share the remaining time through a [rotating order][group-order].
Other approvals and groups listed with a provenance file go through the
usual checks first. The Hub listing grants no credit. Rotation requires
the complete independent group selection and affects release order only.
Partial group selections, explicit revision reads, dry runs and inventories
keep their registered order. Read each publication row by release ID.
The reconciler still reports in registered order.

[group-order]: ../qualification/bronze-transfer-recovery-2026-12-27/rotation.md

The hosted pipeline allows up to 90 minutes for input publication and 15
minutes for inventory within its 120-minute job. Setup, reconciliation and
receipt upload share the remaining time. Runner loss, job cancellation or
exhausting the overall budget can still prevent artifact upload.

Use a separate receipt path for each attempt. Starting either command
invalidates the previous output at its selected path. The command stages a
failed receipt before the first Hub lookup and replaces it atomically after
each release. A progress receipt stays failed until the command finishes.
A stopped run can therefore show which releases finished and which are missing.
If the Hub accepted a commit before the receipt update, check the immutable
revision directly. The next eligible main push or scheduled run rechecks
the registered inputs against the Hub. It never treats a partial receipt as
permission to skip a file or to mark the archive complete.

On every read, reject unexpected paths even when the response length
matches. An already published release must match the requested object
paths, including provenance, before it can receive transfer credit.

The Actions job log repeats the registered transfer totals, publication
counts and inventory revision from the public step summary. The log keeps
the scope warning for a limited preservation batch. The filter excludes
individual release rows. The step retains the original exit status on a
failed reconciliation even if the summary was written. Check the pinned
objects independently before claiming transfer. A missing summary leaves
counts unknown.

Keep the current main fixed while its source-bound publisher is running. Before
merging the next package, receive the actual outcome and reconcile any observed
Hub commit even when the workflow failed. This preserves the workflow's existing
exact-main checks and avoids invalidating a transfer in progress.

## Acceptance and measurement

Use the existing installed native-hook replay, full current-base Strict CI,
privacy/dependency checks and original coverage requirements. After protected
integration, verify the intended blobs on receiving main, its actual checks, the
publisher result, and immutable selected-object identity. Registration,
successful code checks, source transfer and scientific admission are different
outcomes.

The per-release publisher receipt provides the selected manifest, actual Hub
revision, verified objects, missing paths, measured disk budget and optional
cleanup outcome. The package receiving receipt references those existing records
and reports:

- Selected versus actually preserved object counts and bytes, retaining held and
  failed dispositions.
- PRs needed for the package, duplicate implementations avoided, and any
  mandatory separate numerical/scientific change.
- Observed job duration, measured free space and removed source-file bytes;
  removed logical bytes are not a measurement of physical disk reclamation, and
  unavailable measurements remain unknown.
- Required checks actually run and remaining source, method or scientific
  prerequisites.

Use those observations before claiming that batching reduced CI time, storage or
maintenance effort. No new orchestrator, database, Hub repository or paid runner
is needed for this delivery model.
