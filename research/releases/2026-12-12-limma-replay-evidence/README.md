# Complete synthetic limma replay evidence

This preservation release contains the two complete synthetic exchange families
from [Rare Venomics PR #188](https://github.com/edithatogo/rare-venomics/pull/188),
four earlier diagnostic artifacts and the independent all-field receiving
results. Both complete families retain their unmet numerical criterion:
**761 relative-t failures for 22 samples and 20 for 18 samples**. All other
11 numerical fields passed the existing comparison over all 408,966 rows in
each family. The total independent comparison comprised 9,815,184 field values.

The release is evidence preservation. It does not accept the production backend,
activate a scientific consumer, freeze an analysis protocol or claim a biological
result. Publication is complete only after the trusted publisher reports an
immutable verified Hub revision.

## Source and contents

The fresh source is workflow run
[48934076361](https://github.com/edithatogo/rare-venomics/actions/runs/48934076361),
PR head `7e936062d68ea519d38e05f86b78418335260c60`, tested merge
`2c36b661e39cf8685e32af026e79bb1958b8f32e`, and main base
`85c2ffd6813320e1e331358db0dfab1ea88cf8bb`. Each original provider ZIP contains
the complete six-file exchange archive, its byte/hash inventory, runtime
records, original comparison receipt and every retained t-failure row. The six
exchange files are the invented input matrix, design, contrasts, full R oracle,
full Rust estimates and Rust export metadata.

All six original archives use the `artifacts/` prefix.

| File | Artifact ID | Bytes | Scope |
| --- | --- | ---: | --- |
| `scale22.zip` | 16599017900 | 90,531,620 | Complete, n22 |
| `scale18.zip` | 16599157588 | 86,995,794 | Complete, n18 |
| `historical-scale22.zip` | 16314663577 | 30,038 | Earlier failures, n22 |
| `historical-scale18.zip` | 16313389968 | 5,214 | Earlier failures, n18 |
| `historical-blas22.zip` | 16315790647 | 124,474 | BLAS diagnostic, n22 |
| `historical-blas18.zip` | 16313174120 | 17,599 | BLAS diagnostic, n18 |

The historical artifacts originate from run
[48366741842](https://github.com/edithatogo/rare-venomics/actions/runs/48366741842),
head `32f8d927ab91eeae7eec357f9f0e639be29adfa9`, and checkout
`5f2c267088314a814512781eea532f026090e0d8`. They preserve the available original
diagnostics; they did not retain complete historical oracle and native CSVs.
The manifest binds all six original ZIPs to their individual SHA-256 identities,
provider IDs, source revisions, byte sizes and exact outer ZIP member inventories.
The archives total 177,704,739 bytes and remain byte-identical.

`receiving-summary.json` retains every numerical value and acceptance flag from
the completed independent receiver. Its declared projection replaces three
private local path labels and the reviewer label with public labels, and adds
relative distribution identities. `source-acceptance.json` retains the separate
provider/checkout verification, exact-zero reconciliation and interpretation.
Both identify the original receipt bytes and the explicit projection rule.
The earlier overall-workflow status in those receipts remains an observation at
that receipt's snapshot. The manifest additionally includes the later
source-bound completion record: all seven jobs and the overall workflow
completed successfully. Execution success remains separate from the unmet
numerical criterion.

## Full-field dispositions and reproduction

The two `results/n*-all-field-dispositions.bin.gz` files decompress to the exact
613,452-byte original disposition bitmaps. Each field occupies 51,121 bytes in
the field order declared in `receiving-summary.json`. Within a field, row index
`i` is bit `i % 8` of byte `i // 8`, least significant bit first. A set bit means
failure; zero means pass. Trailing padding bits are zero. The axis is
`synthetic-f000001` through `synthetic-f408966`, without row filtering.

The two `results/n*-all-field-failures.csv.gz` files preserve every failed
field/value pair and its binary64 representations. Their original gzip bytes
are unchanged. The complete reference and native tables remain in the original
provider ZIPs, so these failure lists are supplementary rather than the only
retained comparison evidence.

The unchanged authoritative comparison is
[`scripts/qualify_limma.py`](https://github.com/edithatogo/rare-venomics/blob/7e936062d68ea519d38e05f86b78418335260c60/scripts/qualify_limma.py),
SHA-256 `66f827035684b7ab665ad7f02cb82467820994e7d350867d57a851feaf7de765`.
The source-bound receiver and workflow identify the existing per-field
criteria. Reproduction can compare the preserved oracle and native tables
without fitting another R or Rust model. No alternate tolerance or zero-value
handling is introduced by this release.

The fresh failure IDs exactly match the prior 761/20 sets. Unchanged input
identities connect these rows to the earlier exact-rational zero-contrast census:
768 rows in the 22-sample family and 20 in the 18-sample family. Seven of the
22-sample exact-zero rows pass the existing comparison. The 18-sample oracle has
a different full-file digest from the earlier run; native outputs and inputs
are unchanged. This does not identify a particular CPU dispatch or rounding
primitive. The old controlled-BLAS diagnosis and the fresh observed comparison
retain their separate evidential roles.

## Publication route

The existing trusted `publish-hf.yml` hosted pipeline invokes the fixed artifact
preservation helper after its current-main Strict CI prerequisite. The helper
uses the same official Hub publisher, exact-parent commit and immutable
verification functions already used for the earlier catalogue artifact. It
downloads only the six fixed provider IDs, verifies their live metadata and
exact bytes, checks their outer ZIP inventories and CRCs, and never executes
artifact contents. An occupied release is accepted only after complete exact
verification; differing or partial content fails without replacement.

The public destination is `edithatogo/rare-omics-atlas`, under
`releases/2026-12-12-limma-replay-evidence/`. Generated provenance records the
trusted main revision that publishes these bytes. That publication revision
is deliberately distinct from the preserved PR measurement revision. This
release has no registered consumers. See [NOTICE.md](NOTICE.md) for rights,
disclosure and the publication boundary.
