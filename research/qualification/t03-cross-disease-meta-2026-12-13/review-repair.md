# T03 integration review and numerical repairs

Scope: synthetic method qualification for PR #251. No real-cohort analysis,
scientific admission, endpoint change or milestone promotion is included.

Independent review of initial head
`2f85d83f8e08ab1dd517b8a65f38d55fb17ce55a` reproduced both calibration files
byte-for-byte and passed 234 independent numerical comparisons across 30 cases.
It also found three numerical defects despite the original eight tests passing:

- Paule-Mandel returned an unconverged result when its iteration budget was
  exhausted. The repaired solver raises an explicit error instead.
- Finite inputs could yield infinite estimates or heterogeneity statistics
  presented as ordinary results. Weighted summaries and HKSJ now reject
  nonfinite arithmetic and unrepresentable intermediate operations.
- DL squared its raw weights, allowing silent underflow to alter the variance
  estimate. Normalizing the weights before squaring preserves the tested
  dimensionless results at both small and large scales.

The regression suite retains the original scenarios and adds iteration
exhaustion, arithmetic-range and analytical scale-invariance cases. Initial
results remain available at the original head; regenerated calibration belongs
to the repaired implementation and is not substituted into historical evidence.

Distinct declared control IDs reject known shared labels. They do not prove
biological independence; source qualification must establish that separately.
HKSJ here means the modified q-at-least-one variance adjustment and t statistic,
without t-distribution inference. Unsupported numeric ranges remain errors.

The actual local full baseline failed on unavailable native Rust/scanner tools
and dependent checks. Focused Python checks do not replace exact-current-base
installed-hook replay, hosted coverage/provider gates or receiving-main
verification. Actual post-merge observations belong in the existing PR record.

The accompanying Conductor reconciliation records observed receiving evidence
for PRs #247, #248 and #249. It releases their completed path reservations while
preserving every scientific milestone status, dependency and original receipt.
