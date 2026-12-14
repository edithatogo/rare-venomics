# Independent method and admission review

## Decision and scope

A narrowly scoped, append-only execution requalification is defensible. The
current source must remain held for these two reruns until an exact reviewed
binding and its verification are received. This review supports the mechanism
below; it does not approve an implementation that has not yet been inspected or
claim a successful hosted rerun.

The reviewed baseline is `edithatogo/rare-venomics` commit
`d7aa49126004b4923cb9938175731fd422752b6d`. The reviewer is the separate
read-only agent context `/root/requalification_method_review`, applying the R04,
R05 and R06 perspectives of the repository's panel-v2 contract. This is one
actual independent agent context, not three independent reviewers or human
scientific peer review. No repository source, remote state, original scientific
input or result was changed.

The source instructions inspected were `AGENTS.md`, `conductor/index.md`,
`conductor/policy/current.md`, `conductor/workflow.md`,
`conductor/capability-crosswalk.md`, the two received venomics package records,
the active assurance ownership record, and `research/agentic-panel-review.md`
with its v2 JSON contract. The existing
`research/contracts/pr202-post-freeze-engineering-compatibility-2026-12-10.md`
establishes a compatible local precedent: later engineering bindings retain the
original scientific protocol, actual original execution identity, failed
attempts and later date. That precedent is not itself authorization for these
reruns.

## Actual baseline evidence

The companion `baseline-source-evidence.json` records every pinned code/evidence
file, exact original freeze and N1 identities, original execution source, and
the eight scientific output byte checks. `baseline-execution-evidence.json`
records actual commands, interpreter, source hashes before and after, exits and
log digests.

- **Check:** Original first-results freeze

  **Observed outcome:** Byte-identical to original execution source
  `17750903c36273f475dd6110828d04b346dcd98e`; SHA256
  `0e27a53c9466e114618d4c80fed246c1d04dec0ac771f14a15e20812bcf3f98a`

- **Check:** Original VIT freeze

  **Observed outcome:** Byte-identical to original execution source
  `768335fe6474e935ce1ab3e185dafd4bc4c64a6f`; SHA256
  `24b6b45d3a0c50900d7d7f538e2466d37ce5129664a3458d262bdedf61f4c016`

- **Check:** Four original N1 protocols

  **Observed outcome:** All match their original N1 git histories and freeze
  digests

- **Check:** Frozen code/evidence

  **Observed outcome:** First-results has 33 entries; VIT has 30. Each has
  exactly four current mismatches: its workflow, `publisher.py`,
  `pyproject.toml`, and `uv.lock`

- **Check:** Scientific consumers, method helpers and original reviews

  **Observed outcome:** Every pinned scientific/evidence path still matches its
  original freeze

- **Check:** Historical scientific payloads

  **Observed outcome:** All five first-results payloads and all three VIT
  payloads match their original execution inventory size and SHA256, after
  decoding the four gzip CSV containers

- **Check:** Actual first-results freeze reader

  **Observed outcome:** Rejects with `ValueError: qualified code or evidence
  changed`

- **Check:** Actual VIT freeze reader

  **Observed outcome:** Rejects with `ValueError: qualified VIT code or evidence
  changed`

- **Check:** Existing six-module synthetic baseline

  **Observed outcome:** 66 tests passed on the already installed project Python
  3.15.2 in 3.175 seconds

The last two observations are jointly decisive: all existing focused tests can
pass while the actual checkout is rejected. The existing runner tests
manufacture synthetic freezes, so they do not currently prevent an ordinary
dependency change from leaving both actual execution lanes stale. Full
repository verification and hosted execution are separate and are not claimed by
this review.

## Minimal fixed helper architecture

Reuse the current runners, source readers, Strict gate, publisher download
function and output boundaries. Add one small helper shared only by these two
named lanes; no general registry, new scheduler, alternative downloader or
hash-override interface is needed.

1. The helper selects a repository-owned lane definition. Each definition has
  the fixed original freeze path and SHA256, the fixed dated
  requalification-record path, and a finite set of eligible execution paths.
  Callers cannot supply a manifest path, module, command, expected digest or
  exemption through CLI, environment or downloaded data.
2. Read and hash the original freeze before trusting its contents. Keep the
  original readers' exact N1 `git show` comparison, complete protocol family,
  bound historical reviews, original source-manifest checks and immutable Hub
  revision check. The freeze remains byte-identical and is never rewritten as a
  new prospective record.
3. For every original `code_and_evidence` entry, either require the original
  digest or require an exact reviewed before/after pair for an eligible
  execution path. The before digest must equal the original freeze; the after
  digest must equal the actual file. The declared changes must equal the
  admitted observed mismatch set. Omitted, extra, unknown, stale or malformed
  bindings reject the lane.
4. Scientific consumers, statistical/source helpers, protocols, source
  manifests, original review/search/method evidence and source projection bytes
  remain outside the eligible override set. A matching new hash in the
  supplement cannot make any of those changes admissible. Adding or removing
  sources, outcomes, contrasts, feature families or sample/person identities
  cannot be represented as an execution requalification.
5. Bind any new helper and new tests, plus the amended runner tests when
necessary, to exact digests in the requalification record. Review the actual
complete candidate. The record can bind independent review files whose decision
and scope are checked; the review files should bind candidate
source/helper/test/oracle identities without also pinning the whole record that
hashes them. This avoids a manifest/review or helper/manifest self-hash cycle.
6. The protected, reviewed repository source is the authority for the fixed
record. Record its computed SHA256 and the qualification result in each new
execution receipt. The helper need not hard-code the whole supplement's digest
or its own digest. The supplement binds the helper; the original freeze anchor
and finite admission scope remain explicit in code. Do not describe this as
protection against arbitrary malicious code already admitted to protected main.
7. Keep exact-current-main Strict CI and main-only fixed workflow identity as
separate mandatory gates. The supplement grants no new publication, source,
device or scientific admission. A successful requalification check cannot
substitute for the hosted execution or later receipt review.

This architecture matches the integrator's proposed fixed-lane helper and dated
JSON. Its acceptable delta includes the execution-wrapper changes required to
implement the mechanism and diagnostics, rather than pretending only the
pre-existing four mismatches changed. Original scientific test files can remain
intact; changed runner tests are recorded as engineering evidence at their
actual new date.

## Scientific and historical invariants

The old protocols are historical pre-execution specifications. Their
pending/frozen wording, prior-knowledge declarations, dates and original
reviewers must not be edited to describe the later rerun. The new record should
explicitly identify a replay after the original results were known. It must not
label the requalification prospective scientific evidence, independent
biological replication, or a replacement original freeze.

The preserved finite targets remain:

- V01: the same 116 source-reported patient/admission units; the frozen
  measurement windows, conservative censoring states, complete
  transition/missingness families and published Australian aggregate semantics.
  No new patient narrative processing, treatment effect, species model or
  denominator selection.
- Bothrops: the same 14 animal/clinical pairs, full two-representation animal
  summaries, all 13 linked association groups, exact 3,003-allocation null
  family, frozen Holm family and all 14 omission families. No new toxin
  comparison, causal claim or independent validation claim.
- T06 neural benchmark: the same four donor contexts and 24 libraries, exact
  Decimal expression filter, all four frozen contrasts and every
  eligible/excluded feature. No changed transformation, adjustment, pooling,
  threshold or population inference.
- VIT: the same 11 complete people, 22 paired arrays within the 59-array
  inventory, all 18,487 original features, the single prior-to-12-month
  contrast, unchanged Decimal subtraction and binary64 summaries, and no
  exclusions. No raw-CEL reprocessing, cell-mixture adjustment, efficacy or
  inherited-susceptibility inference.

Original N2 records, published payloads and later source-correction addenda
remain evidence at their own dates. If an old output has an acknowledged
interpretive limitation, the replay must reproduce it and link the existing
correction, rather than silently repairing the frozen output. New output or
scientific changes would need a separately scoped analysis decision.

## Decisive verification before acceptance

- **Control:** Actual checkout qualification

  **Required result:** Both exact current lane freezes pass only with their
  exact reviewed supplementary bindings; this check runs in normal Strict test
  discovery

- **Control:** Original freeze substitution

  **Required result:** Any byte change rejects, even if a fabricated supplement
  updates its stated freeze hash

- **Control:** Original science or evidence substitution

  **Required result:** Mutation of a protocol, history, scientific
  consumer/helper, source-manifest pin, original review, or Hub revision rejects
  even if a supplement proposes the changed digest

- **Control:** Execution delta completeness

  **Required result:** Missing/extra paths, wrong old digest, stale new digest,
  a future unreviewed dependency change and a wrong-lane record reject

- **Control:** New code and review binding

  **Required result:** Changed helper/test/review file, missing review, wrong
  decision or mismatched reviewed scope rejects before acquisition

- **Control:** Path and command controls

  **Required result:** Traversal, symlinks and unregistered record/consumer
  paths reject; remote or manifest fields cannot supply commands or
  private-output flags

- **Control:** Trusted execution gate

  **Required result:** Wrong repository/workflow/ref/event, stale main, failed
  or absent Strict receipt cannot start source acquisition

- **Control:** Source receiving

  **Required result:** All 20 first-results and three VIT fixed source objects
  retain exact size/SHA256 at the same immutable Hub revision; no source
  substitution or family shrinkage

- **Control:** Scientific baseline

  **Required result:** Existing 66 synthetic tests still pass under the exact
  Python/dependency runtime; retain their null, rational/Decimal oracle,
  order/label/offset, malformed-family and privacy checks

- **Control:** Real hosted differential

  **Required result:** Compare all eight complete scientific output files to the
  retained historical bytes; permit differences only in the separate new
  wrapper/gate/qualification execution metadata

- **Control:** Failure evidence

  **Required result:** A qualification failure produces a sanitized
  code/path/digest diagnostic receipt before downloads; no provider exception
  text, source rows or private consumer log is uploaded

The fixed payload locations are:

-
  `research/releases/2026-12-11-venomics-first-results/payloads/v01/results.json`
-
  `research/releases/2026-12-11-venomics-first-results/payloads/bothrops/results.json`
-
  `research/releases/2026-12-11-venomics-first-results/payloads/t06/receipt.json`
-
  `research/releases/2026-12-11-venomics-first-results/payloads/t06/feature-response.csv.gz`
-
  `research/releases/2026-12-11-venomics-first-results/payloads/t06/excluded-features.csv.gz`
- `research/releases/2026-12-11-venomics-vit-results/payloads/receipt.json`
-
  `research/releases/2026-12-11-venomics-vit-results/payloads/feature-response.csv.gz`
-
  `research/releases/2026-12-11-venomics-vit-results/payloads/excluded-features.csv.gz`

Decode gzip containers for comparison to the runner's original CSV files. The
immutable execution receipts already retain the expected raw bytes and hashes.
With unchanged scientific code and Python 3.15.2, all scientific payload fields
should reproduce exactly. A tolerance-based comparison must not silently convert
an observed byte difference into acceptance; first explain the discrepancy and
retain it. The old execution metadata is deliberately kept separate because
elapsed time, platform, source commit and run identity belong to each actual
run.

## Findings and attempted falsification

**METH-R06-001 — current source is unqualified (blocking, open).** Direct
execution of both freeze readers rejected the current checkout, while exact
hashing identified only the four declared dependency paths per lane. The gate
should stay closed until the reviewed supplementary mechanism and exact
candidate verification are received.

**METH-R05-002 — synthetic tests omit current repository qualification (major,
open).** The 66-test baseline passed despite both real readers failing. Add an
actual checked-out lane qualification test to routine Strict discovery. A
fabricated freeze fixture is still useful for individual malformed cases but
does not cover real identity drift.

**METH-R06-003 — preflight failure evidence is incomplete (major, open).** Both
`run` functions call `read_freeze` before creating the execution receipt. VIT's
`main` emits only the exception class, so the artifact can retain a passing
Strict prerequisite while losing the qualification reason. A separate safe
preflight receipt is sufficient; expanding raw error disclosure is unnecessary.

**METH-R04-004 — retrospective scientific relabelling must remain impossible
(major, open as an acceptance condition).** A new current-date freeze or broad
new-hash whitelist would erase the original chronology or admit changed science.
The proposed original-freeze anchor and finite execution scope address this
condition in design; actual mutation tests are required before marking it
resolved.

**METH-R04-005 — original oracle evidence is intact (observation).** All four N1
files and both freeze files match their original histories. All eight scientific
outputs match their original inventories. This supports an exact reproducibility
target; it does not itself prove a future runtime rerun.

The strongest alternative explanation for a failed later run is an unqualified
transport/runtime or launcher change, rather than changed biological evidence. A
later passing rerun can establish execution compatibility only. The actual
falsification performed here was to contrast the real source-bound reader
outcome with the synthetic test result and independently hash the original
scientific lineage and outputs. Proposed mutation and hosted differential checks
remain explicitly unexecuted in this review.

## Remaining boundary

No implementation approval, installed-hook qualification, full current hosted
checks, receiving-main observation, live rerun success, new N2 finding or
publication is claimed. The integrator must return the exact completed candidate
for affected review and preserve the actual post-merge receiving and rerun
evidence.
