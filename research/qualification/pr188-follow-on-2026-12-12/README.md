# PR188 current-base and artifact-retention repair

The existing [PR188][pr188] remains draft with an unmet numerical compatibility
requirement. This increment resolves its one current-base conflict and retains
the complete synthetic exchange needed to independently replay future scale
comparisons. It preserves the original producer pins, reference runtime,
comparison code, numerical thresholds and earlier failures.

The receiving base is main `85c2ffd6813320e1e331358db0dfab1ea88cf8bb`.
The [prior-package receipt](prior-package-receiving.json) receives PR220 from
actual source, native-hook, hosted and main evidence. The shared package
register closes that bounded venom-evidence increment and assigns this
follow-on to `WP-LIMMA-FOLLOWON-01`. Parent scientific and numerical holds remain
separate.

## Actual existing hold

The original head is `32f8d927ab91eeae7eec357f9f0e639be29adfa9`.
The latest retained [full-scale run][native-run] completed its diagnostic jobs,
but both numerical receipts report `all_existing_tolerances_met: false`.

| Family | Features | Field comparisons | Relative-t failures |
| --- | ---: | ---: | ---: |
| n22 | 408,966 | 4,907,592 | 761 |
| n18 | 408,966 | 4,907,592 | 20 |

The other eleven fields have zero mismatches in those receipts. All retained
failed rows have exact-zero contrasts. That observation explains sensitivity
to rounding; it does not satisfy the original relative-only criterion. Earlier
762/18 and 722/20 failure observations retain their own source and reference
identities.

The old R 4.5.2 / limma 3.66.0 / OpenBLAS 0.3.26 comparison is an intentional
compatibility requirement. The accepted producer's canonical reference is a
different runtime. A prospective canonical challenge cannot clear this hold.
No canonical job or new numerical acceptance step is added here.

Both upstream producer dependencies are already merged. The live PR targets
`main`, so no base retarget is needed. Empty review-thread and submitted-review
inventories are distinct from the two bots' unavailable quota/subscription
reviews. Those service failures are not source findings.

## Source integration

The only merge conflict was in the T07 plan. The repair preserves every byte
of the current-main plan as an exact prefix, then retains the original PR188
append with only whitespace wrapping and adds a dated held-status explanation.
The original receiving JSON, three diagnostic helpers, original scale oracle,
comparison function and named contract remain byte-identical to the PR head.

The [integration record](integration-status.json) binds these checks and all
four freshly downloaded retained artifact ZIPs. Their checksums and CRCs pass.
The previous full-scale artifacts contain failed rows and complete-file
digests, but omit the full oracle and native exports. Their original successful
workflow execution is not represented as numerical acceptance.

Current main also carries the received submodule applicability and OpenGrep
dispositions that postdate the old assurance failures. Revised-head assurance
checks remain required; those earlier failed runs are preserved.

## Complete exchange retention

The existing scale job now invokes the
[retention helper](../../../scripts/retain_limma_scale_exchange.py) after the
comparison, including when an earlier step failed. It writes a separate
`full-exchange.zip` and `full-exchange-retention.json` without modifying the
original `receipt.json`.

Exactly six relative archive members are allowed:

| Role | Member |
| --- | --- |
| Full invented matrix | `fixture/input_log2.csv` |
| Design | `fixture/design.csv` |
| Contrast | `fixture/contrasts.csv` |
| Complete R oracle | `fixture/oracle.csv` |
| Complete Rust estimates | `received/estimates.csv` |
| Rust exchange metadata | `received/metadata.json` |

Each archived member has an actual byte size and SHA-256. The compressed ZIP
has its own size and SHA-256. Members use fixed paths; symlink and nonregular
sources are rejected. Existing retention outputs are never overwritten.
Missing members and source changes remain explicit incomplete attempts.

Capture streams through 1 MiB buffers with a 512 MiB per-file and 1 GiB total
uncompressed bound. A failed stream's partial ZIP entry still consumes the
total budget and has its actual captured size/hash recorded. Reading every
archived member back to EOF verifies its CRC and binds the manifest to the
bytes actually retained. Completeness describes file capture; it does not
adjudicate CSV structure, numerical parity or scientific admission.

The inner ZIP uses DEFLATE level 6. The outer Actions artifact uses level 0
to avoid recompressing it. The existing 14-day artifact retention, 60-minute
job timeout and R container's two-CPU/10 GiB bounds are unchanged. The original
scale job mapping is identical after removing only this retention step and
the outer compression setting.

## Actual validation and next receiving

The [author validation](artifact-retention-validation.json) records 13 focused
controls, strict lint/type checks and actionlint. Measured combined
statement/branch coverage is 96.13%; branch-only coverage is 92.5%. The controls
include actual source growth during ZIP writing, partial-byte accounting,
symlink rejection and preservation of the original failed numerical receipt.

Two additional executions used the independently recovered original input,
design and contrast CSVs. They retained 87,343,161 and 73,068,502 uncompressed
bytes, respectively, with a measured child peak RSS of 23,711,744 bytes each.
Both correctly exited 1 with exactly three missing outputs: the full oracle
and two native exports. They are large-file retention checks, not new full
numerical runs. No unavailable oracle or Rust values were fabricated.

The initial actionlint-path failure, initial strict-typing failure and missing
local timing utility are recorded with their specific repairs. They are not
silently relabelled as successful attempts.

Final receiving requires the actual complete candidate's native hook and
current checks, independent reviews and the revised PR head. Updating the
existing draft branch triggers the same-repository PR workflow and both n22/n18
jobs. The helper and its tests are added to the narrow path filter. No manual
dispatch, new publisher, paid service or clinical execution is needed.

Receive both complete new artifacts and independently replay the original full
families before reassessing numerical acceptance. The original compatibility
hold remains if its stated criteria still fail.

[pr188]: https://github.com/edithatogo/rare-venomics/pull/188
[native-run]: https://github.com/edithatogo/rare-venomics/actions/runs/48366741842
