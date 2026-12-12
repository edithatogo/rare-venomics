# Issue #30: create and receive the missing clinical reference

Prepared 13 December 2026. Work package `WP-V01-REFERENCE-01` implements the
private annotation preparation and return path needed to progress
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30).
The owner clarified that the requested outcome is satisfying the issue's
remaining requirements for closure. A public release is a separate task.

This package provides executable preparation and intake tools, proposed
[reviewer instructions](reviewer-instructions.md), a source-bound
[protocol draft](protocol-draft.json), and a precise
[closure requirements record](closure-requirements.json). It supplies no
completed clinical annotations, event identities or clinical performance.
Existing received source evidence remains accepted. The current-use
institutional determination remains satisfied within its recorded scope.

## The evidence this package makes collectable

The first proposed task concerns explicit sweating documentation in unchanged
`EVENT_COMMENTS` and `PATIENT_COMMENTS` fields where the expanded source reports
`EVENT_TYPE == "sting"` and the structured `SWEATING` cell is literally blank.
Both comment fields are considered independently, without searching for symptom
keywords to choose examples. The exact source dictionary supplies this narrow
field definition; no actual patient text was inspected to choose the task.

The [existing source protocol](../v01-issue30-2026-12-12/protocol.json) verifies
both original and expanded files, their schemas, source categories and shared
source keys. The annotation candidate uses only the expanded release. Original
versions of the same records are not additional independent examples.

| Evidence | Prepared or checked | Still requires review |
| --- | --- | --- |
| Source/field identity | Hashes and unchanged text | Clinical validity |
| Selected inventory | All comments and no-text counts | Sample adequacy |
| Two first passes | Blank forms and return hashes | Actual independence |
| Record relationships | Mapping, reasons and locked groups | Event identity |
| Reference | Complete labels and exact spans | Clinical acceptance |
| Review effort | Declared observed seconds | Timing accuracy |

The source reviewer may use defensible conservative possible-overlap groups
without claiming that a group is one event. A complete person roster is not a
universal prerequisite. Groups without a defensible dependence boundary remain
held or excluded with reasons. Exclusions and ambiguity are never converted
into null truth.

## Reuse and implementation boundary

The new [intake script](../../../scripts/clinical_annotation_intake.py) is an
offline standard-library adapter around the existing source validator, strict
evidence decoder and evaluator. It introduces no package dependency, model
runtime, new scorer, uploader or public patient-data workflow. Python is used
because these already qualified clinical/source interfaces are Python APIs.

The private reference uses existing `Document`, `Evidence`, `Facts` and
`benchmark_digest` contracts. It contains all admitted documents, evaluation
gold labels only, separate development labels, excluded document identifiers
and empty structured observations for the literal-blank primary stratum.
Existing structured-only, literal and supplemented comparators remain the
comparison route after scientific admission.

The full private inputs and labels are retained unchanged. Technical receipts
contain counts and whole-file hashes, with clinical admission, proven reviewer
qualification, proven independence, clinical performance and public-release
approval all false. Actual aggregate counts require their own disclosure
review. Tests use invented fixtures exclusively.

## Prepare on the approved private machine

Use the reviewed, received code revision and a private directory outside this
repository. The command creates a new directory and refuses an existing one.
It requests restrictive file permissions; the approved environment must also
provide appropriate access controls, especially where POSIX modes do not define
the effective permissions. Do not run real source preparation in public CI.

The source protocol SHA-256 is:

```text
fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267
```

Use the approved instructions SHA-256 recorded in `protocol-draft.json`, or a
separately reviewed successor with its own version history. Paths below are
placeholders for the already received private source files. They do not create
or approve a new processing location.

```sh
v01_review_dir=research/qualification/v01-reference-intake-2026-12-13
python scripts/clinical_annotation_intake.py prepare \
  --protocol research/qualification/v01-issue30-2026-12-12/protocol.json \
  --protocol-sha256 \
    fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267 \
  --original-csv /approved/private/source/original.csv \
  --expanded-csv /approved/private/source/expanded.csv \
  --instructions "$v01_review_dir/reviewer-instructions.md" \
  --instructions-sha256 APPROVED_INSTRUCTIONS_SHA256 \
  --output-dir /approved/private/v01-reference-packet
```

The clinical lead settles the proposed annotation convention and training
before first passes. If that changes the instructions, retain both versions
and prepare a new packet against the agreed hash. Do not silently relabel an
existing packet as governed by changed instructions.

When eligible documents exist, five private files are generated:

| File | Recipient and purpose |
| --- | --- |
| `private-index.json` | Coordinator: private keys, text and document IDs |
| `reviewer-a.json` | First reviewer: blank form and exact text |
| `reviewer-b.json` | Second reviewer: separate blank form and exact documents |
| `mapping.json` | Source reviewer: linkage and partition ledger |
| `adjudication.json` | Adjudicator: resolution after frozen first passes |

If there are no eligible comments, the private index still preserves the exact
source pins and coverage denominators, and the technical status is
`no_eligible_documents`. No empty reference or reviewer forms are created. This
negative feasibility result supports a qualified scope decision; it does not
silently turn a missing reference into a successful benchmark.

Each first reviewer receives only their own form and instructions. The two
forms contain no extractor predictions or proposed labels. Do not use AI
reviews of the software as substitutes for completed clinical first passes.

## Receive completed returns

Keep the returned first passes unchanged, calculate and retain their SHA-256
values, and complete the source mapping and adjudication ledgers. The latter
must bind both first-pass hashes and the locked mapping hash. Hashes must come
from the independently preserved files, rather than being silently recomputed
to accept a changed return. Use a new output directory:

```sh
python scripts/clinical_annotation_intake.py receive \
  --packet /approved/private/v01-reference-packet/private-index.json \
  --packet-sha256 PACKET_SHA256 \
  --first-pass-a /approved/private/returns/reviewer-a.json \
  --first-pass-a-sha256 FIRST_PASS_A_SHA256 \
  --first-pass-b /approved/private/returns/reviewer-b.json \
  --first-pass-b-sha256 FIRST_PASS_B_SHA256 \
  --mapping /approved/private/returns/mapping.json \
  --mapping-sha256 MAPPING_SHA256 \
  --adjudication /approved/private/returns/adjudication.json \
  --adjudication-sha256 ADJUDICATION_SHA256 \
  --output-dir /approved/private/v01-reference-received
```

The validator rejects altered files, altered document strings, incomplete or
extra units, duplicate declared reviewer/person identities, invalid spans,
unresolved final labels, inconsistent exclusions, unreviewed mappings and
groups crossing partitions. A successful return preserves all submitted
originals beside the private `reference.json`. It is a mechanical receipt;
clinical/source review still decides whether the reference is acceptable.

## Evaluation and issue closure

The [dated primary-source triage](prior-art-triage.md) records the bounded
search, established assertion/time/subject methods and the proposed
source-specific documentation question. It found no matching benchmark among
the retrieved results; that is not proof of global absence or method novelty.
Actual sample feasibility, useful scientific contribution and full N0/N1
acceptance remain separate decisions.

After eligible reference review, complete the outstanding N0/N1 decisions in
the protocol draft: exact analysis inventory, justified source strata, grouping
and split, complete metrics, clinically justified error/workload thresholds,
uncertainty method and scientific interpretation. Develop deterministic rules
only on development documents and pin them before evaluation. Then run the
existing comparators and evaluator against the frozen evaluation reference.

Report added exact-supported non-null facts and false assertions separately.
For this blank-structured stratum, omitted structured observations are not
explicit nulls. The existing paired scorer can award correct-empty agreement
for an explicit abstention where an omitted prediction is incorrect. That
agreement change is not recovered clinical information. Retain all error
types, missingness, exclusions, null results and observed review effort. The
existing whole-group deletion range is descriptive sensitivity, not an
inferential confidence interval.

This narrow reference task alone does not answer the broader reporting-origin
and care-pathway questions. The closure record retains them and their evidence
requirements. The blank [source and care review
template](source-origin-care-template.json) prepares a separate private ledger
for those assertions, exact supporting spans or report locations, uncertainty,
relationships and observed review effort. It is a manual supporting template,
not an input to the annotation validator. A clinical/source reviewer must
complete and assess it before any source or care comparison. Keep multiple
reporting sources and first contact distinct from subsequent transport and care.

Native workbook properties and the reported 1,268-record release
crosswalk are source-specific questions; they do not invalidate the received
published CSVs or force an otherwise defensible task to wait for a full roster.
Close issue #30 only after applicable clinical requirements are met or an
explicit scientific scope/stop decision resolves the remaining requirements.

## Qualification and receiving

The prior overlapping [PR #225](https://github.com/edithatogo/rare-venomics/pull/225)
was repaired and received first. Its missing-signal flag no longer asserts
platform absence. The [independent main receipt](pr225-main-receiving.json)
records exact tested/received tree equality, 44/44 full checks and all 19
completed contexts. This substantive package reconciles its accepted package
record and releases the registry reservation; all scientific holds remain.

The before-change strict command was actually attempted and timed out after
45 seconds; [its receipt](baseline-attempt.json) preserves that failure. The
current executor lacks Cargo, so no local full Rust verification is claimed.
The authorised API-staging route still requires actual installed-hook replay,
all full current-head checks, byte read-back and receiving-main verification.
The [after-change strict attempt](local-strict-attempt.json) and its
[complete receipt](local-strict-receipt.json) also retain the local failures:
missing native tools, a missing Limma checkout and a publisher disk-reserve
limit. The first run caught a copied report's broken relative JSON link; its
target filename was repaired in this candidate. Full Python lint, format and
typing passed, while the 655-test harness had one scanner-path failure.
These results do not count as a full local pass; hosted qualification remains
required.

The [engineering receipt](reviews/engineering.json) records 19/19 passing
invented-fixture tests, Ruff lint/format and strict Pyright. Measured new-module
coverage is 315/327 statements and 140/152 branches; the actual branch-aware
patch gate passes at 92.66% against its 90% threshold. The original test failure
is retained: an overly broad sentinel matched the fixed `admitted_documents`
receipt key, and the repaired assertion checks the actual opaque identifiers.

Independent reviewers examine source/clinical interpretation and privacy/linkage
separately. Both independently replayed the 19 tests. Privacy review also used
384 input mutations (363 rejections and 21 format-valid acceptances) and checked
immutable originals, related-record grouping and empty-reference rejection.
Review repairs retain no-text coverage,
a valid negative preparation result, explicit conservative grouping and generic
errors without private content. Their software reviews are distinct from human
clinical annotation. The panel and actual local verification records preserve
the scope and unresolved full hosted/receiving gates at candidate preparation.
Milestone statuses and scientific admission are not promoted by this adapter.
