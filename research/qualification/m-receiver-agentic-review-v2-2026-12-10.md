# Private no-fit M/design assembly qualification

**10 December 2026, Australia/Brisbane.** Implementation and invented/reference qualification are complete. Final exact-candidate independent review and root-owned integration gates remain pending. This is not actual selected40 receiving, N1 freeze or scientific admission.

## Exact candidate

Base `1e5a69bf63b6ec3cd36975b0fcd0a9a714f59e65`; no candidate commit exists. The six-file patch SHA256 is `d686889085d1357644e2b8bf9a491b3e33230e33e8638272086ededcec2d1fa4`. No root checkout, active QC source/cache, workflow, N1/track document or remote was modified.

| Path | Git blob |
|---|---|
| `scripts/post_qc_design.py` | `612f56380945883613cf5ee5098cb7031eecade1` |
| `scripts/tests/test_post_qc_design.py` | `08532a72990bd624c3ca5ae93f57d8d992cc5cf3` |
| `scripts/native_named_consumer.R` | `dd357f7bfb4028d858e6ade39208bf8bce612bcd` |
| `scripts/tests/test_native_named_consumer.R` | `71a7a0c12fee6cf2ef7852c57917357fea6cee72` |
| `scripts/cohort_m_receive.py` | `a11f22b8579423377777022a40ac1a19d39afb23` |
| `scripts/tests/test_cohort_m_receive.py` | `8974de5f199ec3050e03038ba6a3269fd37b01ca` |

## Behavior

The assembler reuses the exact post-QC input bindings and categorical coding, revalidates native assay outputs, and writes separate study bundles with opaque qc-* axes. It streams every fixed-denominator feature and copies literal native M/NA tokens. It requires a source-bound ready design and the existing named reader's supported domain; no retention rule, 95% threshold, feature selection or imputation is introduced.

The original public reader and family entry remain synthetic-only. An explicit private_hm450_candidate_no_inference reader produces report-only family readiness and hash-bound receipts. It does not invoke fitting, common regions or E3. A sample-axis guard rejects private qc-* matrices at atlas_fit_family before limma; genomic region row IDs and existing numerical methods are preserved.

## Observed verification

| Check | Actual result |
|---|---|
| Python RED/GREEN | Initial missing-helper/module errors retained; final 26 tests pass in 6.197 s. |
| Full Python/publisher harness | 400 Python tests run: 399 pass, one known missing-gitleaks failure. All 98 publisher tests at this frozen implementation base pass. |
| Focused changed-line branch coverage | 171/185 = 92.4324%; unchanged 90% threshold. Initial 88% attempt retained. |
| Native fit-boundary RED | Baseline invented qc-* axes reached a traced lmFit entry; trace stopped before fitting. Corrected source rejects before limma. |
| New native receiving checks | Eight invented features, 12 invented samples, 12 rejections, zero fit calls; shared family arithmetic agrees. |
| Complete native regression harness | Pass with R 4.5.2 / limma 3.66.0: 20 permutations, 18 invalid-file cases, 10 mutated-study cases, original synthetic fits/common regions and all retained identity/missingness checks. |
| Actual invented Python → R | Separate 20/18 invented sample bundles, eight probes each; two complete rows ready and six missing rows held, with all admission/fit flags false. 1.939 s. |
| Fixed feature width | 408,966 × eight invented samples, all rows retained, 40 literal NA tokens preserved; 408,926 report-only ready and 40 held. 47.507 s; 138,112,210 retained bytes. |
| Local full Strict before/after | Both exit 1; 48 checks, 35 failed before; 48 checks, 35 failed after. Same failed check/exit pairs: true. |
| Local Ruff/Pyright | Full after-run lint, format and strict types pass. |
| Hook setup | Exit 2: explicit privacy/scanner paths missing. No commit attempted. |

Missing local Rust/cargo, actionlint and gitleaks explain the retained Strict limitations, including the existing history-scan harness failure and unfulfilled combined Rust/Python patch gate. Targeted native tests used a separate bubblewrap launcher with image/library read-only and only the isolated test worktree writable. These results do not claim a complete local Strict pass, owner-device acceptance or peak R process-tree memory.

The earlier launcher mount failure, fixture row-name assertion, incomplete full-width fixture, and initial coverage failure are retained. The repairs altered the launcher/test qualification where appropriate; they did not relax the production numerical or admission contracts.

## Actual review contexts and findings

capability_audit is the implementer and verifier, so its checks are not independent approval. In a separate context, design_review identified the actual fit-boundary weakness before implementation. Its final exact-code review was deferred to root's actual selected40 adjudication priority; the earlier finding does not count as final acceptance. No six-specialist panel or separate third red-team context is claimed.

| Finding | Disposition and evidence |
|---|---|
| M-R05-01: accidental fit entry | Repaired and traced RED/GREEN verified; final independent code review pending. |
| M-R04-01: prospective design/family rules | Existing coding and arithmetic preserved; readiness remains report-only. No actual retention/N1 decision. |
| M-R06-01: source/axis/literal binding | Malformed/rebound/private-route/failure cases reject; actual invented roundtrip and full-width assembly pass. |
| M-R06-02: final integration acceptance | Held for exact independent review and applicable hosted candidate/replay/receiving evidence. This is not a new institutional permission request. |
| R01/R02/R03 actual scientific eligibility/adjudication | Not applicable to this engineering-only qualification; not counted as passed. |

## Strongest alternative and attempted falsification

Passing invented/reference checks can coexist with an inadmissible or structurally unusable actual cohort. It can also coexist with failures in an untested final merge tree. This qualification therefore establishes only the bounded no-fit implementation behavior and leaves actual adjudication, source-bound design, N1, final independent review and integration gates explicit.

Actual attempts challenged bare-matrix fitting, producer substitution, stale or forged receipt fields, reference/sample axes, literal missingness, undeclared native outputs, unavailable/private execution routes, interruptions, no-overwrite, and full feature-width preservation. All actual tests and failed attempts are retained. Actual selected40 assembly and disease-effect inference were not attempted.

## Integration handoff

Root can apply the exact six-file patch after active QC-bound work is complete, obtain independent exact-code review and execute the repository's existing hosted gates. Recreate the actual structural design receipt against the integrated post_qc_design source before no-fit receiving, because its receiver hash changes with the shared helper refactor. This is a receipt refresh using the same declared adjudication, not an invented new retention decision. Keep actual cohort outputs private and N1/scientific acceptance at their existing owner.

The paired JSON binds all six SHA256/Git blobs, evidence hashes, actual role attribution, retained failures, runtime/reference identities and unresolved gates. No optional Rust PR188 prerequisite, new workflow or new blanket institutional permission is introduced.
