# Decision-support continuation review — 20 December 2026

This proportional [panel-v2 review](../../agentic-panel-review.md) binds draft
[PR447](https://github.com/edithatogo/rare-venomics/pull/447), source
`c2740afb3f2f856f2084dc1cf34846ba551d22d3` and tree
`75172bae617304bfb07fc553ef0b66b2d612d03f`.
The [machine-readable receipt](continuation-review-2026-12-20.json) retains
reviewer scopes, exact blobs, findings, counterexamples and evidence.

**No blocking source finding remains in the reviewed code, tests and
documentation.** This is a static source-review result. Exact-candidate
native-hook and hosted checks, changed-source model execution, serial ownership
and receiving remain held. All 14 reviewed blobs were independently re-fetched
at the candidate revision and matched the reviewed identities.

## Actual review and independence

Two separate agent contexts performed cross-component read-only reviews.
`gliner_diagnosis` independently reviewed the routing repair and reference
evaluator, including their amendments. `routing_execution_review` independently
reviewed the GLiNER repair, the integrator's five documentation/evidence blobs
and retained execution artifacts. Each authored a different component; neither
agent's review of its own implementation is counted as independent.

Both contexts applied R05/R06 engineering roles using the session-declared
GPT-6 Astra Pro model. Actual runtime build and model diversity were not exposed.
This is not a human expert panel or independent multi-model review. R01–R04
scientific admission checks are not applicable to this metadata-only increment
and are not counted as passes. Empirical adequacy and calibration remain
unqualified.

The reviewers inspected immutable source and bounded engineering ZIP/JSON
metadata in memory. They did not execute changed project code, retain a local
checkout or raw issue corpus, or launch a workflow. The integrator reports that
candidate checks are starting; no candidate pass is recorded here.

## Findings and repairs

- **ROUTE-CONT-R05-001.** The pinned tokenizer lacks the legacy calls used by
  the failed runtime. The repair configures truncation, compiles the tokenizer,
  compares uncapped and bounded encodings and retains finite failure
  diagnostics.

  **Disposition:** Source repair independently reviewed; actual repaired-source
  native execution held.

- **R05-01.** The original 512-token fixture retained three-element masks/types.
  The replacement sets all three arrays to 512 and makes the session fake
  require matching input dimensions and batch size one.

  **Disposition:** Resolved by static repair/re-review only; hosted regression
  pending.

- **EVAL-CONT-R05-001.** The original evaluation CLI could overwrite an input
  when an output aliased it. The guard now checks all five paths before
  evaluation or either write, rejecting equal, hardlink, symlink and indirect
  aliases.

  **Disposition:** P2 resolved by static repair/re-review only; hosted
  regression pending.

- **GLINER-CONT-R05-001.** Zero decoder cutoff retains diagnostic scores; exact
  configured-vocabulary validation rejects incomplete or invalid vectors. The
  downstream advisory threshold remains 0.8 and entity threshold 0.5.

  **Disposition:** No blocking source finding; actual complete-score run
  pending.

- **CONT-R06-001.** Baseline and failed-run identifiers, artifact hashes, counts
  and resources agree with retained evidence. Current-open scope and seven-route
  versus 17-label separation remain explicit.

  **Disposition:** Source/evidence consistency confirmed; no empirical
  admission.

- **CONT-R06-002.** The existing 44-check pass applies to the pre-change base.

  **Disposition:** Exact-candidate gates and receiving held.

- **CONT-R06-003.** PR447 records a proposed serial handoff and expressly
  preserves incoming PR443 metadata.

  **Disposition:** PR443 receiving or explicit writer release must be
  established before integration.

- **CONT-R06-004.** There is no accepted independent routing cohort, held-out
  model result or per-label writer qualification.

  **Disposition:** Real-case utility, calibration and automatic-label admission
  remain held.

Routing production is blob
`b361ed6095d2f2cdc3e8a1f46638296ce0d725cf`; its amended tests are
`b50e5fc6165b6e787fedd0224fb4651a673ac954`. The original test finding remains
traceable to `01472dbeaaee6cfae277ad73f16b4845ff5aa389`.

The amended evaluator is
`a75db0d0a0682b5bfc078745a22609f1dcb7d889`, with tests
`a28df9907b98580a08fb4afe2526f395af7bce16`. Independent source re-review
confirmed that only the guard and its invocation changed from the originally
reviewed evaluator. Metric accounting and unverified-qualification flags were
preserved. Regression source covers 18 input/output alias combinations,
mutually hardlinked outputs, input/input aliases and unchanged bytes with no
partial report. These are inspected tests, not newly observed passes.

GLiNER runtime `1f5c79964c60d7c796215b3a814c6b642de27e1a` changes score
selection/retention and complete-vocabulary validation only. The pinned
upstream decoder includes scores equal to its cutoff, including zero, and the
processor does not encode that cutoff in model-facing tokens. Unknown,
duplicate, missing, Boolean, nonfinite and out-of-range scores fail closed.
Controlled labels/scores and hashed spans remain the public projection; raw
titles and entity literals remain excluded. Structural completeness supplies
neither calibrated confidence nor semantic correctness.

## Retained actual execution

The [pre-change Strict run](https://github.com/edithatogo/rare-venomics/actions/runs/50522831169)
at `d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a` passed all 44 checks with a
clean source and elapsed time of 499.477 seconds. Its artifact is
`17323882360`, 582,960 bytes, ZIP SHA-256
`393af5f5c98a24567e36e93f356ed11a2d0aa9d0329a9172f52408b3116d45ab`.
The receipt SHA-256 is
`02be5d0f59b23156b1542bff35041643eed97ecaff5c05d92e3d03aec7d991ea`.
This pass qualifies the baseline only.

The [first live routing run](https://github.com/edithatogo/rare-venomics/actions/runs/50564906620)
on that same base failed. Installation, runtime audit and input preparation
passed; model execution and reporting retained nonzero failure statuses.
All ten cases remain represented: three deterministic cases, four unavailable
residuals and three truncation holds. Model calls were zero, elapsed runtime
970.115 ms and peak RSS 77,848 KiB. Artifact `17340314701` is 3,951 bytes,
ZIP SHA-256
`78edaf762067bfc081e76ffea02e4f62212895c9f4a80c4a918ac3966ff01c96`.
Its controlled error did not expose the exact exception. Source review
established the incompatible pinned API calls; changed-source execution remains
necessary. Collection was reported page-complete and freshness was not rechecked.

The earlier GLiNER development comparison processed 20 titles, scored 19 and
excluded one unresolved case. It abstained on all 19 at the original threshold;
rules exactly matched 17 of 19. That exposed development result is retained
without being treated as human review, held-out validation or proof of the
changed complete-score implementation.

## Counterexamples and competing explanations

The separate reviewers challenged permissive API mocks, impossible tensor
shapes, the zero-score boundary, missing/invalid vector handling, input/output
alias preservation, source-text projection and unauthenticated independence
declarations. Those were actual source-based counterexample reviews and prior
artifact checks. They were not newly executed native or accuracy experiments.

The strongest alternative remains that deterministic rules are the better
operational choice. More scores or plausible nearest-cosine routes can add
little benefit while increasing correction burden. Exposure to the small
development reference can inflate apparent agreement, and software reference
flags cannot authenticate independence or freeze timing.

The evaluator retains current-open snapshots. Closed historical replay requires
a separately reviewed input contract; records must not be relabelled as open.
Seven-route agreement cannot qualify the distinct 17-label task. No minimum
support, performance threshold or label-activation criterion is invented here.

## Serial ownership and remaining gates

The exact candidate's Assurance and T09 manifests retain a **proposed** serial
metadata handoff. PR443 still supplies incoming T09 metadata that must be
preserved. Before receiving PR447, the integrator must establish PR443 receiving
or explicit writer release, reconcile the exact current base and repeat affected
qualification. Creating this isolated draft and review does not release that
hold or grant a competing writer authority.

Installed native-hook replay, full hosted checks, repaired routing execution,
fresh GLiNER score diagnostics and receiving-main verification remain separate
requirements. Any later receipt/metadata commit must preserve the reviewed
blobs and obtain applicable exact-source gates. Earlier review and failure
records remain unchanged. Automatic labels, scientific admission, A07 completion
and closure of the wider Assurance package are not accepted by this review.
