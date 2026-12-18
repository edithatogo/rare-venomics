# Independent engineering review

18 December 2026. Actual separate agent contexts; no human peer-review claim.

## Decision

The bounded storage decision and optional replay source are accepted after the
repairs below. Production storage and scientific readiness are unchanged.
Exact-current-base native-hook replay, protected checks and receiving-main
verification remain required for repository delivery.

## Reviewers and dissent

`medallion_audit` inspected existing code, current result records, ownership and
the architecture documents. `storage_replay_review` independently inspected
replay source, all attempt bindings, runtime pins and retained outputs. It also
read all four original freezes in fresh processes and independently repeated
both optimized-Python rejection paths. Both reviewed read-only. The separate
`storage_alternatives` agent authored the experimental code; its self-checks
are not counted as independent review.

The strongest competing explanation is that the present file/manifests already
solve the observed problem. All four candidates passing this small fixture
does not establish a performance winner or justify a production migration.
This dissent determines the adopted decision.

## Resolved findings

### Finding: STORAGE-DOC-01

Repair and evidence: Describe whole-analysis reuse without implying
partition/stage incremental recomputation.

### Finding: STORAGE-DOC-02

Repair and evidence: Separate storage replay materials from scientific numerical
qualification.

### Finding: STORAGE-DOC-03

Repair and evidence: Shared writers alone do not favour Iceberg; retain DuckLake
and simpler alternatives.

### Finding: STORAGE-DOC-04

Repair and evidence: Declare actual workload, concurrency, time/memory,
retention/recovery and cost budgets before a production comparison.

### Finding: STORAGE-DOC-05

Repair and evidence: Separate executed metadata checks from future export,
retention and per-operation measurement.

### Finding: STORAGE-REPLAY-01

Repair and evidence: Reject optimized Python before any action; both independent
negative checks pass.

### Finding: STORAGE-REPLAY-02

Repair and evidence: Verify Python, all package versions, requirements hash and
extension bytes/version/path; retain thirteen entry controls.

### Finding: STORAGE-REPLAY-03

Repair and evidence: State that the fixture does not qualify molecular
references, rights, numerical arrays or general missingness.

Exact candidate source hashes, granular role findings and limitations are in
[review.json](review.json). Historical failures and successful later attempts
remain separately bound in [execution-history.json](execution-history.json).
The full local baseline remains a failure; no failed gate is called a pass.
