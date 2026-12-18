# Independent review and integrated verification

The [machine-readable review](review.json) binds the exact source hashes and
retains attempted falsification, findings, repairs and limits. The reviews
used separate agent contexts: the design author reviewed the source
adapter, and the source author reviewed the design and core graph code.
Neither reviewer represented a review of their own implementation as
independent. The integrator separately replayed complete outputs and the
three requested failure cases. This is model-assisted engineering review,
not human scientific peer review.

## Findings retained and repaired

- **EG-F01:** Missing required release silently reduced 16 files to 13.
  Disposition: Required-release check; independently rejected.
- **EG-F02:** Eight unit labels could describe seven known people.
  Disposition: Renamed declared-label count; repeats remain excluded.
- **EG-F05:** A missing private path appeared in CLI stderr.
  Disposition: Safe error category; no path or identifier emitted.
- **EG-F06:** Synthetic scope accepted reviewed identity provenance.
  Disposition: Scope and evidence basis must agree.
- **EG-F07:** Interaction-only terms could falsely satisfy adjustment.
  Disposition: Each varying technical factor needs its own effective
  main-effect coding; independent singleton and nonempty cases held.
- **EG-F08:** A synthetic path test inherited the hosted runner context.
  Disposition: Declare each fixture environment and retain independent
  hosted-runner, PR-event and PR-ref rejection cases.

Every repair has a regression and an independent recheck. The privacy
reproduction used an invented identifier in a temporary fixture; no real
private data was consumed or disclosed. Present public source evidence was
complete before the release-membership repair; the finding concerned an
inconsistent future or rebound inventory.

## Actual checks

The integrated suite passes 72 tests under pinned Python 3.15.2 with
warnings treated as errors. The measured combined statement/branch
coverage is 99.6%; graph and source adapters reach 100%, and the design
adapter reaches 99%. Ruff, format and strict Pyright checks pass.

All 62 generated public bundle files are byte-identical on replay. Every
one of the 61 files declared by the manifest has the recorded byte count
and SHA-256; the manifest does not recursively hash itself. Both public
invocations exit 2 because the twelve study projections retain explicit
holds. That is a complete diagnostic outcome, not scientific acceptance.

The integrator's synthetic positive control has 16 eligible observations,
rank 4 and 12 residual degrees of freedom. When disease is confounded with
platform, the same observations give rank 3 and the disease contrast is
non-estimable. Repeating one confirmed participant holds both affected
assays and leaves 14 eligible units. An uncertain participant relationship
leaves participant and family unresolved and excludes the affected assay.

The independent statistical reviewer also checked 64 small deterministic
designs against a separate modular Gaussian-elimination oracle, including
absent groups and fractional contrasts. All classifications agreed.

The external PR review identified an interaction that generates no columns.
An independent 48-case challenge also tested nonempty interactions across
platform, batch and tissue, both interaction orders, confounded and balanced
disease groups, and explicit main-effect presence. The repair holds every
interaction-only case without changing columns, rank or contrast estimability.
Balanced models with technical main effects remain ready; actual aliasing
remains non-estimable. All twelve public design results remain unchanged.

The concurrent [partial repair](interaction-review-repair.json) is retained
with its original hashes and verification limits. Its additional regression
checks the transition from an unsupported-adjustment hold to an aliasing
hold after adding a genuine platform main effect. The final source and test
hashes in the review receipt identify the stronger integrated candidate.

The [spelling qualification](spelling-qualification.json) checks the exact
generated identifiers using the pinned native checker. It replaces new
global regex allowances with finite, case-sensitive identifier mappings in
two basename types. Exact tokens pass only in those types; unrelated text
and every baseline-detected near miss still fail. Source IDs and source text
remain unchanged. This is not a directory or content-hash exemption.

The final export was independently checked again: report counts and four
relative table references agree with the complete TSVs and manifest. Only
duplicate JSON exclusion rows were removed; the API and row-level TSV
evidence remain complete.

The hosted full harness exposed one ambient-environment assumption in a
synthetic path-guard test. The production private-data route restriction
correctly rejected the hosted context before the test reached its intended
path assertion. The [fixture repair](hosted-fixture-repair.json) changes only
the test environment. The author passed 30 tests in each of three contexts;
an independent reviewer checked the repaired method under five inherited
environments. All 72 focused tests also pass with hosted PR variables, and
the public bundle remains byte-identical. The failed hosted receipt is
retained; current-candidate native and hosted gates require a new pass.

The [concurrent receiving audit](receiving-integration.json) examined the
graph/design functionality received with PR383. It acknowledges functional
overlap and distinct operating contracts. The existing orchestrator remains
the sole execution owner; this catalogue projection does not replace its
private consumers. Its new public inventory contains no approved sample
rows, and all nineteen inputs to this projection remain unchanged.

## Acceptance boundary

No remaining blocking finding was identified in the examined code,
provenance, privacy, linkage or categorical-design scope. The initial
failed strict baseline remains in [baseline.json](baseline.json); actual
focused and integration checks are in [validation.json](validation.json).
Current-candidate native-hook, hosted and receiving-main evidence remain
separate mandatory gates recorded by the PR and verification runs.

An algebraically estimable model can still have invalid ascertainment,
QC, independence or transportability. A missing cell estimated by an
additive model is extrapolation, not an observation. The current public
catalogue cannot supply private approved rows. These scientific conditions
remain held, while the historical selected40 Kabuki acceptance is retained
in its exact original scope.
