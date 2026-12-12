# PR188 independent numerical and retention review

## Decision and exact scope

Accept the reviewed **artifact retention source repair**. Keep the original
full-family numerical compatibility requirement held: **761 failed t comparisons
at n22 and 20 at n18**. No numerical correction, new runtime, tolerance change,
scientific admission or complete new hosted exchange is accepted by this review.

One actual separate reviewer, `/root/verification_setup`, covers R04, R05 and R06.
The reviewer did not author the retention helper, its tests, workflow or producer
numerics. Independent reconstruction and artifact challenges were written outside
the repository. This is proportional engineering review under panel v2.

The candidate is an uncommitted source bundle based on
`85c2ffd6813320e1e331358db0dfab1ea88cf8bb`, receiving original PR188 head
`32f8d927ab91eeae7eec357f9f0e639be29adfa9`. The machine-readable companion binds
every subject and original artifact/input/result identity.

| Reviewed subject | SHA-256 |
| --- | --- |
| Helper | `441b36d8919fd81004283dfa4fd33fc90543eb722f913772344bb035f190e78e` |
| Tests | `41b0f74e82f96fee4c9d51bf17f2b963b40b743d4832a57ee8f0306511c09fa7` |
| CI | `7adc934682bdb05d0b57ac80094675b8d1335dc235223e98b49a2f93f4319eb7` |

## Original numerical finding

Each original family contains 408,966 features and 4,907,592 numeric fields.
The unchanged matching function reproduces every retained failed t comparison.
Eleven other fields have zero failures in the original complete-comparison
receipts; their full output tables were not retained, so those totals are not a
new independent full-output replay.

| Independent check | n22 | n18 |
| --- | ---: | ---: |
| Retained failed t comparisons | 761 | 20 |
| Exact-zero case contrasts across the complete family | 768 | 20 |
| Failed rows among those exact-zero contrasts | 761 | 20 |
| Failed rows with the prescribed missing observation | 0 | 0 |
| Largest absolute failed t difference | 4.245e-15 | 8.180e-16 |
| Coefficient-bit changes under BLAS profiles | 759 of 780 | 26 of 34 |

All six original input CSVs were independently reconstructed byte for byte and
match their historical hashes. An independent exact Frisch–Waugh–Lovell
projection audited all 817,932 feature rows. Both complete and missing-observation
designs retain positive exact case residual sums of squares. These checks
challenge changed inputs, omitted features, missingness and rank loss.

The supported explanation is floating-point QR/BLAS evaluation order near an
exact-zero coefficient. A moderated t statistic divides that coefficient by its
moderated standard error. Implicit standard errors from the serialized nonzero
estimate/t pairs differ by at most 9.13e-13 and 1.24e-13 relatively, much less than
the failed relative t differences. Together with controlled BLAS sensitivity,
this argues against a dominant empirical-Bayes or BH defect. It does not trace a
particular internal primitive or identify every original CPU dispatch.

The existing relative-only t rule remains failed. Setting the Rust value to zero
would still fail at least 778 of the 781 retained comparisons because their R
reference values are nonzero. No zero snapping, absolute floor or row filtering
was applied or recommended.

## Contract and runtime distinction

Producer merge `11c603d61bf3ee581f8c0dffd83d0fec4ff3088a` and guard merge
`275289c30e3f86c8504bc1bb8a7f6c1424c4ca84` are already present as exact source
objects. The guard changes no Rust source or Cargo bytes. Its runtime boundary
does not silently supersede PR188's separately retained OpenBLAS requirement.

The original attempts used R 4.5.2, limma 3.66.0 and OpenBLAS 0.3.26 with one
thread. Their diagnostic job deliberately reports `comparison_observed` while
`all_existing_tolerances_met` is false. Neither a successful job nor an upstream
merge establishes complete numerical compatibility.

A canonical-profile full-family challenge could help separate runtime effects
from family-size effects, but remains prospective. No such job, runtime choice
or new acceptance gate is part of this repair. It could not clear the existing
OpenBLAS hold by substituting a more favorable oracle.

## Retention repair and attempted falsification

The original eight-member scale artifacts contain hashes and failed rows, but
lack the full oracle and native output tables. The repair retains exactly six
fixed members: input matrix, design, contrast, full oracle, native estimates and
native metadata. It streams a DEFLATE ZIP with a 512 MiB per-file limit and 1 GiB
total limit, reads every member back for CRC and SHA-256, and preserves the
original numerical receipt separately. Incomplete captures remain explicit.

All 13 author controls passed independently on Python 3.15.2. Seven additional
independent challenges checked complete capture and unlisted-file exclusion,
missing output, an external symlink, source growth, a mid-read error, changed
source metadata and refusal to overwrite an existing attempt.

The integrator's preliminary partial-copy accounting finding is repaired in the
reviewed source. Under a seven-byte total budget, an independently induced
growth interruption retained six bytes and rejected every later two-byte member.
A read interruption retained a two-byte prefix and two later two-byte members.
Both receipts hash and count every actual partial member and remain incomplete.
The original comparison receipt stayed unchanged in all seven challenges, and
all three numerical/scientific/production acceptance flags stayed false.

Independent readback of both actual large-input retention ZIPs matched all six
reconstructed source CSV hashes. They contain 87,343,161 and 73,068,502
uncompressed bytes. Both correctly report the oracle and two native exports
missing; neither is a complete exchange or numerical rerun. No outputs were
invented to fill those gaps.

Seven comparator, oracle, contract, receiving and diagnostic files match the
original PR head byte for byte. The original scale job also matches after
removing only the added retention step, outer-upload compression setting and
three inherited action-comment spacing changes. Runtime, producer pin, full
families and all numerical rules are preserved.

## Remaining receiving boundary

The companion JSON records original ZIP identities, all reconstructed input
hashes, historical output hashes, complete dispositions, reviewer evidence hashes
and the actual targeted commands. Detailed private audits remain retained in
`follow-on-188-evidence/numerical-review/`; this locator does not claim a portable
hosted run.

No fresh full floating-point replay occurred: this local environment has no R or
container runtime, and the prior complete oracle/native outputs are absent.
The next authorized unchanged-runtime workflow can retain those complete files
for independent comparison of all 12 fields. Final integrated native-hook and
hosted source acceptance belong to the integrator's receiving step. The
historical 761/20 numerical hold remains in force regardless of retention success.

## Narrow comment-format amendment

The complete health check identified three action-version comments needing one
additional preceding space. The workflow now contains 50,011 bytes with the
updated subject hash above. Independent inspection confirms exactly those three
spaces at lines 760, 763 and 810; PyYAML 6.0.3 parses the prior and repaired
workflows to equal objects. No action pin, command, condition or runtime changed.

Both earlier review files and the 50,008-byte workflow are preserved privately in
`pre-comment-format-amendment/`. The JSON records their hashes, the exact proof
and updated author-validation identity. Helper and test bytes are unchanged.
Numerical and retention controls were not rerun for this formatting-only repair.
The retention-source acceptance and original 761/20 compatibility hold are
unchanged; full integrated receiving remains pending the integrator's gates.
