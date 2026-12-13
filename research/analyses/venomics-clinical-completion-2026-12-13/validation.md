# Review, validation and integration record

## Scientific and source review

The package uses actual agent reviews under the owner's review-only direction.
Root is the production writer and integrator. Separate first-pass sessions,
the adjudicator, source/report reviewer, independent source/results reviewer,
method reviewer and Bothrops numerical reviewer retain their actual prompts,
execution records and evidence. Session declarations and consistent retained
logs do not prove provider-authenticated independence or independent errors.

The [clinical prospective review](clinical-prospective-review.json) and
[method review](comparison-method-review.json) precede real extraction.
The method review found two defects in the initial adapter: input bytes were
hashed and then reread, and the aggregate destination could overwrite an input
or private prediction. Repairs reuse verified byte buffers and reject output
collisions before extraction, with exclusive output creation. Focused
adversarial tests and an independent recheck accepted the final method before
the [N1 freeze](clinical-n1.json). The old findings remain in the review record.

The [clinical numerical/semantic review](clinical-result-review.json)
independently checks the 861-document inventory, all issued assertions,
reference-relative metrics, field strata, source-record additions, hashes and
chronology. It accepts two source-supported assertions, with the one-block,
same-model-reference, no-clinical-validity and no-human-workload limits.

The [source-care review](source-care-review.json) independently checks the
all-field 1,013-record ledger and its corrected v2. Initial decisions and six
finding classes remain preserved. It accepts source-scoped assertions and
explicit unresolvable states; it does not recover a unique-person denominator
or actual first-reporter/care sequence.

The [Bothrops prospective review](bothrops-prospective-review.json) and its
[N1](bothrops-n1.json) precede the extension run. The independent
[original-source numerical reconstruction](bothrops-result-review.json)
reproduces the full 52-test, 65-adjustment, 52-representation and 728-omission
families without importing production modules. The final report review
preserves its [initial wording findings](bothrops-final-report-review.json)
and [accepted repairs](bothrops-final-report-review-v2.json).

The [completion review](completion-review.json) records the integrated
reporting, Conductor, disclosure and implementation checks. No model-based
biological discovery, human clinical validation or optional model execution is
substituted for the work actually performed.

## Local code verification

The required before-change full strict command was attempted and its
[actual failed receipt](local-baseline.json) is preserved. This workspace has
the pinned Python environment but lacks the native Rust, Gitleaks and
Actionlint toolchain and the isolated native privacy-scanner configuration.
The initial central context-engine absence was repaired using the repository's
pinned bootstrap; context validation then passed.

The targeted comparison, Bothrops and existing intake suite passed all 40
tests. Ruff and Pyright passed. Focused branch-aware coverage was 97% for the
comparison adapter and 99% for the Bothrops extension, 98% combined. The full
local Python harness ran 676 tests with five skips and one error: the
history-gate test could not obtain its required clone-local privacy-scanner
configuration. That run is retained as a failure, not described as a complete
pass. The mandatory after-change strict attempt and concrete remaining local
failures are recorded in [local validation](local-validation.json). That
after-change run also caught the not-yet-written completion-review link.
The actual review/validation files were then added, an invalid work-package
evidence-kind value was corrected to the existing `acceptance` enum, and the
local-link/JSON/work-package/71-milestone contract, context and diff checks
passed. Neither validator nor scientific code was changed to accommodate a
failure. The original failed full receipt is preserved; a local full pass is
not claimed.

The scientific computations were executed privately using the frozen source
bytes. Public hosted checks use code and synthetic fixtures; they do not
receive eAtlas narratives, labels, detailed mappings or predictions. The
Bothrops original-source independent reconstruction is separate scientific
evidence and is not inferred from CI success.

## Exact-source integration route

The existing authorised API-staging route applies because local native hooks
cannot run without their pinned toolchain. No hook or gate is bypassed. Before
merge, the protected candidate must pass the actual installed-hook commit
replay on the exact current-base merge tree, all full hosted checks, privacy
and provider checks, and changed-file Git blob readback. The returned artifact
must bind the observed base, candidate and tested tree.

Merge is followed by receiving-main verification against the tested tree and
all applicable checks. Those observed SHA/run/artifact/receipt identities are
recorded in the actual PR and issue #30 discussion. They are not prefilled in
this report as future successes. Per Conductor's receiving policy, routine
post-merge observations stay in that PR/CI evidence record and the next
substantive package reconciles the package's receiving metadata; no
receipt-only follow-up PR is created.

The previous PR #227 was independently received at main
`93968810f7ba54158b5261b5a3d385f1ebc7da0c`, with all 44 full checks and all 19
receiving contexts completed successfully or with their expected conditional
skips. Its [receipt](pr227-main-receiving.json) closes that prior package's
ownership reservation. It does not qualify the new candidate automatically.
