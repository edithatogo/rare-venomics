# Technical and disclosure review

Engineering receipt, typed source representation, disclosure and publication
controls for the 50 reviewed measurement files. No new study, method,
scientific result or participant release.

The [review record](review.json) binds the findings to the indexed trees,
evidence and reviewer roles. The assessments cover engineering only.

## Decision

Accept this exact technical conversion and the bounded non-participant
release candidate for protected verification. Only the GSE299394 engineered-
cell projection and factual file index are eligible. The publication claim
remains held until current-main checks, the protected writer and complete
immutable receiving pass. No participant derivative, assay linkage or
scientific method is approved here.

A perfectly reproducible conversion may preserve a misleading label, a
technical replicate or a biased source. An exact join can be arithmetically
correct without establishing a participant relationship, an intended clinical
unit or a mapped gene.

## R03-MS01 · Source meaning

**Observation · resolved**

Among five tables across six primary series, only GSE116300 and GSE218186
explicitly provide beta matrices. Prior header-only receipts did not
establish numerical meaning. A file size or a beta label is insufficient for
normalization.

Check full source identity and structure and preserve all other channel types
separately.

## R03-MS02 · Membership counts

**Observation · resolved**

Four catalogue hashes matched. There are 527 assay memberships for the six
primary series and 1,039 for the 18 core series. These are recorded
memberships. They cannot count unique individuals or justify linkage.

Use file-local technical keys, preserve null person counts and avoid
assigning a single platform to mixed series.

## R03-MS03 · Measurement denominator

**Observation · resolved**

The register has 44 array objects across 23 series and six sequencing-related
objects. Seven array series have only raw archives. GSE152427 has a
reference-only raw archive. Selected results in GSE199836 do not establish
complete measurement coverage.

Exclude unselected objects and keep raw and sequencing holds visible.

## R03-MS04 · Release authority

**Observation · resolved**

GSE299394 has 17 catalogued assays and 34 IDAT entries. A different technical
comparison retained private outputs. Neither fact supplies release authority.

Require a source- and destination-specific disclosure decision and technical
review. The owner restricted publication to reviewed non-participant Silver
and disclosure-safe metadata. R03 checked the engineered-cell source notice,
full qualifying evidence, fixed destination, unit lists and only admissible
numerical identity. R06 confirmed the same scope.

## R03-MS05 · Header roles

**Major · resolved**

The first fallback could accept reversed channel roles when pairing failed.
Separating columns cannot repair an incorrect measurement name.

Validate roles against the source profile before pairing. Retain one
unconfirmed GSE125367 field as unspecified. R03 rejected all 62 reversed
pairs. Crossed keys retained all 124 separate columns and all 44 neutral
positions stayed unspecified.

## R03-MS06 · Identifier validity

**Major · resolved**

Some literal missing markers passed the initial probe syntax check. A
placeholder could become an artificial key.

Reject missing-like tokens before writing while preserving distinct suffixes.
R03 tested missing markers and nine malformed axes or fields. The converter
rejected each invalid case.

## R03-MS07 · Join identity

**Major · resolved**

An accession can have multiple files with repeated markers and source
positions. An accession-only join can inflate row counts.

Join each axis using the accession, full source digest and its local key. R03
challenged source scope with a digest matching only its prefix. The full
digest and both axes now participate in the join.

## R03-MS08 · Projection compatibility

**Observation · resolved**

The canonical synthetic schema requires resolved entities. A faithful source
projection has unmapped markers, structural nulls and unavailable participant
annotations. Canonical scientific readiness cannot follow from a successful
technical join.

Name a separate technical profile and preserve the canonical validator
unchanged.

## R03-MS09 · Bounded transport

**Observation · resolved**

Five invented wrong responses failed. Simulated interruptions allowed exact
recovery and three truncated reads ended in rejection with no incomplete
destination. A transient error can be retried. A digest mismatch is terminal.

Preserve byte verification and bounded retries.

## R03-MS10 · Independent map equality

**Observation · resolved**

Across three uneven groups and eleven limits, SQL row counts could remain
correct when a repeated map key replaced a missing key. Complete equality
rejected this and ten other malformed cases. A count is necessary but
insufficient for the two axes.

Retain the independent mapping comparison and exercise the count-preserving
substitution on actual Arrow tables.

## R03-MS11 · Unit alignment

**Observation · resolved**

All 50 object and notice identities matched. All 24 source channel lists and
unit lists aligned. The other 26 objects retain null lists. These are
original units and disposition metadata.

Keep the single unresolved signal unspecified and all non-matrix units null.

## R03-MS12 · Resource bounds

**Major · resolved**

Three large technical joins raised OutOfMemoryException on the first full
attempt. The replacement limits feature batches but also loads row groups and
both metadata axes. The grouped cell-line query has a different workload.
Passing synthetic cases cannot establish hosted memory headroom.

Receive all six actual jobs and the complete grouped preflight on the pinned
runtime. R03 independently matched both hosted summaries and all 72 Parquet
file identities. All three failed inputs passed twice. The largest observed
process peak on main was 2,715,388 KiB. This evidence applies to the fixed
input set and runtime.

## R05-B01 · Serial Bronze handoff

**Observation · resolved**

A separate recovery candidate made changes to both shared package records.
The original Silver commit had already passed all 44 local checks on the PR
484 base. The work records require a serial handoff. The conversion and
publishing code are unchanged across this handoff.

Preserve the checkpoint, recovery logic and all Silver outputs. Recheck on
the new protected base. R05 compared all 23 paths. All six recovery files and
15 release files matched, including modes. Both ownership records agreed and
all 14 affected pins matched. The integrator reproduced the identical
combined tree after PR 485 landed.

## R05-P01 · Occupied family replay

**Major · resolved**

Changing just the producer revision changed provenance for an otherwise
identical family. Recomputing historical provenance with current main can
turn verified reuse into a conflict.

Check exact earlier producer and provenance separately from current-main
authority. Reject changed or partially occupied families. The receiver checks
original ancestry, profile equality and the prior publisher identity against
exact provenance. R05 tested matching current and earlier producers and four
altered records in memory.

## R05-P02 · Evidence for public files

**Major · resolved**

A technical run can succeed with separate unpaired fields. It initially
lacked the fourth Parquet identity and a 17-key query. Those receipts cannot
support a decision about publication.

Check the actual temporary tables, read back the index and retain all
identities and the grouped query digest independently of technical success.
The hosted core job emits a separate scope-checked result. R05 matched the
three numerical objects, factual index, notice and grouped query to the
retained profile on both revisions.

## R05-P03 · Receipt minimization

**Major · resolved**

Invented extra fields, duplicate keys, fractional byte counts and oversized
expansions escaped the original receipt checks. No disclosure was observed.
Unconstrained future output could escape via always-run upload.

Validate the allowed technical fields at creation and receiving. Reject
duplicate keys and check integer types, bounds and nested identities. The
producer and receiver now require exact fields, counts and limits on both
success and failure. R05 repeated all four classes of malformed input and
confirmed rejection.

## R05-P04 · Metadata failure

**Minor · resolved**

Initial metadata failure could leave a zero-byte redirected receipt. Such a
file cannot account for failed inputs.

Produce one fixed failure disposition per selected input with no external
error text. An injected metadata exception returned both invented failed
dispositions with no exception text. R05 checked the resulting fields.

## R05-P05 · Dry receipt identity

**Major · resolved**

An early handoff accepted duplicate keys, extra fields, numeric lookalikes
for booleans and an occupied status for an empty destination. Regenerated
files stayed fixed, but the check did not prove exact agreement with the
original dry run.

Regenerate every field for the observed destination and compare the complete
canonical receipt bytes before invoking the writer. The writer now compares
exact canonical bytes against the fresh dry result including occupied-family
readback. R05 rejected 44 altered receipts before the Strict check or writer.
Three valid cases passed, and neither occupied case wrote any files.

## R05-P06 · Lifetime of the synthetic HTTP failure

**Minor · resolved**

The first full release verification failed in the publisher suite. An earlier
mock HTTP error kept its response open. The runtime emitted a warning
containing its synthetic marker during a later test. Late fixture cleanup
made the existing privacy assertion depend on garbage collection. The warning
contained only invented text.

Register the mock response with the test case and retain the original privacy
checks, exception handling and all source operations. The integrator observed
four late warnings in four reproductions before repair. All twelve mock
responses closed after repair without late warnings. All 41 PRIDE fixture
tests passed. R05 independently verified the syntax tree and teardown
behavior.

## R06-C01 · Bronze coverage

**Observation · resolved**

The reviewed 25 series contain 24 matrices, 20 raw archives with 2,964 IDAT
members and six sequencing-related files. The denominator counts objects and
membership records. It cannot establish people or independent observations.

Bind the complete path, size, release and digest set and retain the archive
inspection tiers.

## R06-C02 · Scope of the source review

**Observation · resolved**

Seven series fall outside the original 29-accession statement. Their separate
public notices cover the facts in the index. Four contribute nine files to
transient integrity checks. The earlier unsubmitted P1 draft does not grant
authority. Format checks on already public files do not admit a human
analysis.

Keep covered and additional sources distinct. Exclude controlled inputs,
linkage and human study admission.

## R06-C03 · Published diagnostic scope

**Observation · resolved**

The layout evidence contained structural categories. Hosted upload paths
select individual technical receipts. Original sample labels and source
measurements were absent from the observed evidence. The observed scope was
appropriate. An exact field contract is needed for future changes as
identified under R05-P03.

Keep error messages, labels, raw cells, signed URLs and temporary files
outside artifacts.

## R06-C04 · Non-participant release

**Major · resolved**

The GSE299394 prefix showed two groups of 17 columns. Permissive technical
marker syntax cannot establish the public content of a full matrix. This
source alone is a candidate for numerical release. Eligibility requires
complete vocabulary and key checks, notice and a destination-specific
decision.

Require an exact non-participant file, approved typed fields, 17 verified
pairs, zero unknown probe forms, no annotations or sample labels, and
immutable byte checks. R06 rechecked the five expected preflight identities,
the full 818,992 cg probes with zero other classes and exact 17 pairs. The
profile limits output to the eight fixed files under the specified public
release. Publication requires separate live confirmation.

## R06-C05 · Spill files

**Minor · resolved**

The first join used a default DuckDB temporary directory. Temporary output
could outlive cleanup of a single object.

Confine spill files to the temporary workspace and verify cleanup on success
and failure. The join and preflight now put spills under the per-object
temporary directory. R06 checked cleanup and the explicit paths on the
release candidate.

## R06-D01 · Failure disposition after occupied readback

**Observation · resolved**

A verified destination may be read before a supplied dry receipt is rejected.
The final status must pass even when an earlier subcheck succeeded.

Use the top-level result and all receiving evidence together. R06 verified
that the repaired writer retains the eight-file scope, excludes supplied
exception text and rejects altered inputs before any upload.

## R06-R01 · Source file locators

**Observation · resolved**

Two GSE199836 file locators retain a submitter-provided exclusion label in
existing public filenames. These are original file-level facts. The index
adds no person attributes, links or observations.

Retain the source notices and avoid any anonymity claim. R06 compared the
original Wave 2 provenance with the source-index fields.

## R06-R02 · Release selection

**Observation · resolved**

The five preflight object digests were disjoint from all 69 table digests for
the other matrices. The file selection agrees with the owner restriction.
Neither arithmetic nor disjoint hashes alone determine sensitivity.

Keep the same fixed scope and check disclosure alongside identities. R06
separately checked the nine input identities, normalization code, six
retained shard digests, 24 table records and the main summary digest.

## R06-R03 · Actual publication claim

**Blocking · held**

The review candidate contains a public preflight and conversion receipts. It
has no receiving result at an immutable Silver revision. Eligibility for
protected publication leaves the transfer claim unverified.

Require current-main Strict, the guarded upload or exact replay, eight
immutable byte checks and the remote grouped query. Record receiving
separately.
