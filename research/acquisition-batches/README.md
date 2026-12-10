# Reviewed acquisition batches

The batch is the review and execution unit. A batch plan binds an **existing
source ledger** by SHA-256 and declares resource limits. It does not copy a
second inventory or change source rights, publication scope, Conductor
readiness or scientific admission. One reviewed plan can qualify its compatible
objects and be retried without a new PR for each source or execution.

## Implemented pilot

| Plan | Existing authority | Execution |
| --- | --- | --- |
| [Series][series] | [20 accessions][intake] | Original TAR/gzip |
| [Platforms][platforms] | [6 objects][refs] | Exact bytes/SHA-256 |

`geo-series.json` uses the existing 20-accession matrix, with at most three
concurrent jobs. `geo-platform.json` covers the six exact platform supplements
and 45 recorded occurrences, checking complete gzip CRC after the predeclared
byte counts and SHA-256.

Both existing workflow callers use the same [acquisition action][action] and
[tested runner][runner]. The workflows retain their existing events,
same-repository/current-main restrictions, read-only permissions, runner
classes, job timeouts and aggregate-only artifact retention. The new
implementation and plan paths also trigger their relevant qualification lanes.
The shared action pins the repository's existing uv 0.13.13 and Python 3.15.2
versions; the runner uses only the standard library and does not install the
publisher's dependency set. No scheduler, publication identity, credential,
research consumer or new workflow is introduced.

Originals live only in a temporary directory and are deleted after each object.
The runner records source identity, expected and observed byte/hash values,
format outcome and failure type. TAR inspection retains counts, checks safe
members and bounds, and does not extract data or claim nested gzip CRC checks.
Gzip checks stream to EOF without inspecting data rows. Failure on one object
preserves its receipt and allows independent objects to continue. Truncated
gzip, invalid deflate, incomplete HTTP framing, changed bytes and disk holds
are covered by the regression suite.

The reviewed limits cap each transfer at 6.5 GB for the series lane and 170 MB
for the platform lane, require free disk reserves, reject redirects before
requesting the destination, and bound retries/time. The format checker
additionally limits expanded gzip bytes and TAR member counts. These are
resource limits, not new scientific QC thresholds. Changing a ledger, expanding
a batch, or changing its resource authority requires review and a new content
pin; a runtime retry of the same reviewed selection does not.

## Deterministic selection and resumption

From the repository root, inspect a batch without network access:

```sh
uv run --no-project --python 3.15.2 python scripts/acquisition_batch.py plan \
  --batch research/acquisition-batches/geo-series.json --accession GSE199836
```

Execution uses `run` and an explicit `--output` directory under ignored
`artifacts/` or outside the source tree. The existing Actions callers supply
`GITHUB_SHA` and `GITHUB_RUN_ID`. Local execution must supply the exact
checkout revision with `--source-revision`; the receipt also binds the actual
runner's SHA-256. An uncommitted local candidate is not a protected-integration
receipt. `--object` can be repeated to select a bounded subset of already
declared names. Unknown, duplicate or inconsistent selections fail before
transfer.

Each execution creates a new `attempt-NNNN.json` and retains earlier attempts.
`--resume PATH` requires the same plan, ledger, code, source revision and
selected objects. It records the prior receipt's digest and **re-downloads and
verifies all selected bytes**. Because these lanes discard raw inputs, a
previous status cannot safely replace a new byte check. A forged success
therefore supplies no new acceptance, and a failed object cannot be promoted by
editing a receipt. This implementation reduces repeat review and branch
creation; it makes no claim of reduced repeated transfer cost. Publication
remains with the existing trusted publisher, and its own immutable read-back
criteria are unchanged.

## Observed result and measurement limits

The [10 December local pilot][pilot] executed two already reviewed public
platform references totalling **6,027,603 bytes**. Both matched their existing
size and SHA-256 pins and passed full gzip CRC. A second execution consumed the
first receipt and independently re-downloaded and reverified both objects. The
first and resumed executions took 9.082 s and 8.109 s respectively; these are
observations, not a controlled performance comparison. Both removed the
temporary originals. No cohort files or scientific analyses were executed.

The exact candidate passed 15 focused test methods, Ruff and strict Pyright on
Python 3.15.2. Recorded coverage is 269/270 statements and 104/106 branches
(99.2% combined). The tests exercise unsafe/mismatched plans and paths,
arbitrary source locators, resource limits, independent failures, byte
revalidation, resume identity mismatch and preservation of failed observed
identities. The aggregate attempt receipts and source/code pins are retained
alongside the summary; the two earlier local attempts remain marked as
historical after the HTTP framing correction. Hosted qualification, the
native-hook replay and receiving-main checks are separate integration outcomes.

The two workflow callers shrink from 240 lines to 92 lines plus one 32-line
shared component. The tested runner and tests add code outside YAML; this is a
measured reduction in duplicated workflow implementation, **not a reduction in
total code size**. No PR-volume percentage or total CI saving has yet been
measured. The package-level observer should compare future accepted
capabilities, PR counts, repeated runs and receiving outcomes before extending
the approach beyond the successful pilot.

[series]: geo-series.json
[platforms]: geo-platform.json
[intake]: ../qualification/bronze-methylation-acquisition-2026-12-08.json
[refs]: ../qualification/bronze-platform-ancillary-receiving-2026-12-09.json
[action]: ../../.github/actions/acquisition-runtime/action.yml
[runner]: ../../scripts/acquisition_batch.py
[pilot]: pilot-2026-12-10/summary.json
