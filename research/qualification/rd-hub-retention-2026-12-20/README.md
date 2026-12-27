# Durable public study evidence on Hugging Face

20 December 2026. This continuation extends the existing trusted publisher in
`WP-T08-MEDALLION-CONTRACTS-01` for the received rare-disease graph and study
orchestrator. The owner requested hosted execution and durable Hub retention of
inputs and outputs. This is a public planning retention boundary; scientific
admission remains with the existing study and private-replay contracts.

## Existing implementation and the remaining gap

PR386 received the graph and design generator; PR390 received its integration
with the sole study orchestrator. Run `50565030576`, attempt 1, at source
`d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a` generated and verified the current
public bundle. It contains 61 files: 57 sealed run objects, their manifest and
three outer inventory/index receipts. The original Actions archive is 251,041
bytes, SHA-256
`452d79fb8ec3c0d51eb07c770a6607178e32f510edfb6c687bece86e3ffd3268`.
Its 14-day artifact retention was not a durable Hub archive.

The 62 frozen source files total 3,984,465 bytes. They include all 41 code/runtime
pins in the output manifest. Many are represented only by immutable Git and
checksum references in the original ZIP. Nine additional notices add 39,612
bytes, giving the source companion 71 files.
The companion source snapshot closes
that byte-retention gap without altering the original run or its graph.

## Receiving contract

The versioned profile is
[`rare-disease-evidence.json`](../../experiments/rare-disease-evidence.json).
Its independent review binds the public scope and finite input/member layout.
The receiver validates the exact workflow, repository, branch, successful run,
attempt, producer revision, artifact digest and complete archive inventory.
It reuses the existing batch and orchestration verifiers, then checks the three
outer inventory/index bindings and every frozen source hash.

Historical source is read on an ephemeral standard GitHub runner. The receiver
uses current reviewed verification code; historical source files are retained
as data. Producer and publisher revisions remain separate. Independent source
reads use four workers and deterministic ordering. This is parallel receiving,
not a claim that held scientific analyses executed.

The preserved family includes the unchanged Actions ZIP, exact member and
provider records, the frozen source snapshot and source-specific attribution,
and a separate preservation record. Original `uploaded:false`, absent eligible
samples and held scientific results remain unchanged. Large assay values stay
in their existing immutable Hub files. No private participant rows or raw
measurement files enter this public profile.

## Automatic operation and manual receiving

The existing `publish-hf.yml` schedule selects eligible completed public runs.
Its `hosted-rare-disease` target supports an explicit manual invocation. The job
waits for the existing scheduled writers, independently requires current-main
Strict success, and uses the same resource-scoped OIDC publisher. Publication
requires a successful dry run and its exact unchanged selection. The reviewed profile
permits changes to eleven named project control files and
the finite code/runtime set when canonical verification succeeds. Source data,
rights, dispositions, frozen protocols and notices remain pinned to reviewed
bytes. A changed source family or output layout requires a new profile review.
Discovery has an explicit 100-run bound; exceeding it or receiving an incomplete
provider listing fails with a recorded hold rather than silently omitting runs.

The existing publisher performs parent-commit protection, no-overwrite checks
and complete immutable readback. Receipts retain the observed Hub revision and
failure state; temporary source, extraction and cache bytes are removed. An expired
provider artifact can be restored only from an already retained,
completely verified immutable Hub family. The receipt keeps provider freshness
held separately; it does not manufacture a new GitHub qualification. Failed or
unsupported producer attempts retain explicit exclusions. The original
scientific orchestration stays dry-run by default.

## Validation and remaining boundaries

The focused tests exercise provider identity, complete source/output closure,
public scope, altered bytes and sidecars, immutable publication, source races,
cleanup and workflow permission/ordering contracts. Receiving requires the real
installed native-hook replay, all protected hosted checks and an observed
current-main preservation/readback run. Implementation is not evidence that an
upload already occurred.

The historical 10 December Kabuki metadata recovery remains a separate question.
The inspected storage archives and registered Hub inventory contain earlier
adjudication/design lineages but not the two required original hashes. This
receiver preserves available approved evidence; it does not recreate missing
scientific decisions or reopen an already accepted benchmark.

## Independent engineering review

The actual R05/R06 review is retained in
[`implementation-review.json`](implementation-review.json). These are scopes of
one independent agent review. R01–R04 are not applicable to this engineering
change and are not counted as scientific passes.

- Finding: RD-RET-01
  - Receiving decision: Reconstruct canonical public output using current
    trusted code.

- Finding: RD-RET-02
  - Receiving decision: Bind finite source, member, rights and control-path
    review sets.

- Finding: RD-RET-03
  - Receiving decision: Verify retained Hub bytes and preserve
    expired-provider holds.

- Finding: RD-RET-04
  - Receiving decision: Bind the original seed carrier and any available
    provider identity.

- Finding: RD-RET-05
  - Receiving decision: Download and verify every immutable object and both
    ZIP inventories.

- Finding: RD-RET-06
  - Receiving decision: Recheck current-main and Strict authority immediately
    before writes.

- Finding: RD-RET-07
  - Receiving decision: Reconcile bounded run attempts and record explicit
    exclusions.

- Finding: RD-RET-08
  - Receiving decision: Check immutable file type and size before fallback
    downloads.

- Finding: RD-RET-09
  - Receiving decision: Preserve the existing workflow and original transport
    guards.

- Finding: RD-RET-10
  - Receiving decision: Hosted tests, receiving-main execution and actual Hub
    readback pending.

Static receiving does not establish the final execution result. Actual hosted
run links and immutable publication receipts remain the acceptance evidence.

## Known output IDs, 25 December 2026

[Scheduled run 51737574808][rd-id-run] stopped during bundle validation before
upload. All 43 known outputs in the approved archive use the producer's
`sha256:` prefix and 64 lowercase hexadecimal characters. The receiver
rejected the colon. The old test used a plain ID that the producer cannot emit.

The [independent review][rd-id-review] records the producer comparison
(R05-ID-01) and malformed receipt checks (R06-ID-01). The corrected receiver
verified all 61 archive members and 71 source and notice files in a local
replay. A valid ID format alone proves neither identity nor eligibility for
reuse. Retention still requires a hosted dry run, the same selection at
publication and complete immutable readback.

[rd-id-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51737574808
[rd-id-review]: known-output-review-2026-12-25.json

## Planning archive readback, 25 December 2026

[Run 51751839413][cache-run] verified the dry run and wrote five objects at
`97d4c36415c5475ed416b27fef7e5b71b64fd750`. All three JSON downloads and
both ZIP metadata hashes matched. The next step failed with `ReleaseError`
during `immutable_readback`. Keep that attempt failed. Verifying ZIP metadata
alone does not prove that the archived files can be read.

The [offline regression][cache-test] reproduced a failure at the regular-file
check. The pinned Hub client normally links snapshot paths to cached files on
Linux. The receiver rejects linked inputs. The `hosted-rare-disease` job now
sets `HF_HUB_DISABLE_SYMLINKS=1` before the client starts, so both dry and
upload processes use regular files in the job's temporary cache. Cleanup and
the original file and archive checks stay in place. The setting applies on
the existing schedule and manual target only.

For receiving, compare `dry-run.json` and `publication.json` from a successful
current-main run. Require the same selection, profile and object inventory,
a verified `immutable_planning_readback` at the reported Hub revision, and
unchanged hashes for both ZIPs from the prior attempt. A different publisher
commit has its own three evidence paths. Occupied paths must match before
any addition. A recovered copy retains the original provider's qualification
hold. This archive contains only approved public planning records.

The [independent review][cache-review] records the cold and warm tests
(R05-C01, R05-C02), changed bytes and links (R06-C1) and the separate
hosted acceptance check (R06-C2).

[cache-review]: archive-cache-review-2026-12-25.json
[cache-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51751839413
[cache-test]: ../../../tools/hf-release/tests/test_rare_disease_evidence_workflow.py
