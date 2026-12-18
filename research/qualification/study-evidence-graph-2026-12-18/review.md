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

| Finding | Observed counterexample | Final disposition |
| --- | --- | --- |
| EG-F01 | Missing required release silently reduced 16 files to 13 | Required-release check; independently rejected |
| EG-F02 | Eight unit labels could describe seven known people | Renamed declared-label count; repeats remain excluded |
| EG-F05 | A missing private path appeared in CLI stderr | Safe error category; no path or identifier emitted |
| EG-F06 | Synthetic scope accepted reviewed identity provenance | Scope and evidence basis must agree |

Every repair has a regression and an independent recheck. The privacy
reproduction used an invented identifier in a temporary fixture; no real
private data was consumed or disclosed. Present public source evidence was
complete before the release-membership repair; the finding concerned an
inconsistent future or rebound inventory.

## Actual checks

The integrated suite passes 68 tests under pinned Python 3.15.2 with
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

The final export was independently checked again: report counts and four
relative table references agree with the complete TSVs and manifest. Only
duplicate JSON exclusion rows were removed; the API and row-level TSV
evidence remain complete.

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
