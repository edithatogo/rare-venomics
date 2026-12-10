# PR202 native history consumer qualification — 10 December 2026

The six-file consumer repair reuses the published central history scanner at
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`, received after the protected merge of
central PR408. The exact consumer base is
`46f250de85e37b5834226ada1bef36b2eca0f317`.

## Observed result

Actual full-history execution returned **8 detected, 8 exactly reviewed
nonsecret findings, 0 blocking**, exit 0, in 6.339 seconds. The adapter emitted
no stderr, raw paths or matched content. It preserves the review counts instead
of reporting that no findings existed.

The complete local Strict command was executed before and after the change.
It remains **failed**, with 32 failed checks after versus 33 before. Across all
48 check/exit pairs, the only change was `history-secrets`, exit 1 to exit 0.
The final harness passed 443 tests with five documented separate-runtime skips;
all 114 publisher tests passed. Ruff lint/format and Pyright passed. Existing
Python coverage measured all 43 changed executable hook lines, 100%, using the
final run's XML. This is separate from the failed mixed-language coverage gate.

Rust/Cargo and actionlint are unavailable locally; the limma contract reports
missing cargo and the complete coverage gate cannot open Rust XML reports.
The original base46 proof JSONs intentionally remain unchanged in this
isolated checkout, so the default current-source scan still reports its eight
receipt-label findings. The parent's reversible publication projections are a
separate integration item and were independently scanned with zero findings.
The initial eight Pyright narrowing errors and their corrected green result
are retained, as are the complete failed Strict receipts.

## Narrow source change

The native history check now calls `scripts/hooks.py scan-history`. That entry
reuses the existing validation of an external, clean, exact-pinned checkout,
Python3.15.2 isolated environment and Gitleaks8.30.1. It invokes central
`--full-history`, preserves its exit result and safe count fields, and hashes
any finding paths before they enter the native log. Malformed/error output,
missing or modified tools and timeouts remain failures.

CI prepares the same pinned tooling before both the actual PR staged-hook
replay and the ordinary non-PR Strict command. Push, merge-group, schedule and
manual routes therefore receive the necessary setup. The separate hosted
privacy action uses the same central main pin.

Static comparison confirms ten existing hook function ASTs are unchanged,
including staged execution, index/tool validation, installation and environment
isolation. The default current-source scan block is byte identical. Central
history retains `--all --full-history --diff-merges=first-parent --no-ext-diff
--no-textconv`; its staged mode still forbids reviewed-nonsecret admission.
No local allowlist, detector-policy copy, ref deletion or history rewrite was
introduced.

Five new tests cover command/count fidelity, safe projection, malformed/error
results, missing/wrong/dirty tooling, timeout/unavailable execution and setup
on every Strict route. The existing actual Git/Gitleaks regression still
proves a removed merge-only fictional canary is detected; its unchanged old
selector negative control misses that canary. No real matched values are added
to fixtures or this public record.

## Exact delivery and review scope

The patch is `consumer-history-repair.patch`, 26,743 bytes, SHA256
`d71bc7109e72100599fc3e555ad4f8841973c771a8ce250f39d1dccb43ebb88b`.
An isolated application to the six exact base files reconstructs every final
SHA256/Git blob in `consumer-file-pins.json`. No remote branch, root worktree or
PR199 source was changed. Root has coordinated the necessary two overlapping
PR199 paths (`scripts/tests/test_verify.py` and `research/ci-plan.md`) for a later
refresh after PR202 receiving.

This record is authored by `/root/capability_audit`, the implementation and
qualification owner. It is not an independent review of its own code. The
separate `/root/design_review` context received the frozen patch and pins;
its own bound receipt supplies independent source acceptance. Root owns
integration and the current-base hosted gates.

The final integrated candidate still needs actual hosted Strict, privacy,
assurance, coverage/provider and native-hook/tree receiving. No local production
commit-replay pass is claimed here. Central PR408's required policy/CodeQL
checks passed; its separate offline-image job stopped at runtime policy source
selection and is not an image qualification pass. Earlier head46 failures and
original proof bytes remain preserved.

No cohort rows, disease effects, scientific admission, frozen N1 decisions or
numerical bodies were changed. Newly recovered historical scientific execution
is reconciled by the separate factual successor; this repair concerns future
invocation and repository controls.
