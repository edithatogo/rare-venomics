# Optional document-intake qualification

This [work package][package] defines a bounded engineering increment for
native-PDF extraction and optional CPU document models. It uses fixed
synthetic controls first and preserves source identity, extraction failures
and evidence locations. Its output is an advisory document receipt.

The phases below define acceptance boundaries. They are not execution
receipts or a second readiness register. Actual commands, outputs, failures
and review evidence must be recorded and bound in the package before any
execution or receiving claim. Scientific readiness stays in the existing
[dependency graph][dependencies].

## Observed execution and the 20 December continuation

[PR #373](https://github.com/edithatogo/rare-venomics/pull/373) was received at
`a778df2a5fb5a580a9a9a3eded0cc11a91ce5a2a`. The preserved
[hosted baseline](hosted-baseline-2026-12-18.json) binds the actual Docling
run, artifact digest, raw raster extraction, native-hook replay and receiving
Strict CI. Its native PDF recovered six of six reference literals. Its OCR
recovered four of six: the identifiers were read as `ISYN-001` and
`ISYN-002`. Seven of nine table cells and two of three column headers matched.
The successful process and historical green workflow did not enforce those
recognition requirements. They are not exact-recognition acceptance.

The continuation adds `evaluate-synthetic` to the existing intake command.
It verifies the manifest, source, receipt, code, page, backend and OCR
configuration identities. It recomputes literal matches from retained text,
checks Docling's nine exact cell positions, and writes a separate acceptance
report. Attached signs, identifier continuations and extended units cannot
satisfy an exact literal. Existing output files cannot be overwritten.

Header flags are scored separately; successful literal/cell recovery does not
qualify those flags, complete table semantics, invented content outside the
references or real scientific documents. The generic `qualify` command remains
an observational extractor. The evaluator returns failure when its bounded
acceptance condition is unmet. `--report-only` retains a failed comparison
without promoting it; identity/schema errors still fail. The workflow uses
that option only for the explicitly observational PSM 3 baseline.

The fixed PDF, raster generation and reference answers are unchanged. Docling
compares Tesseract's automatic segmentation (PSM 3) with sparse-text
segmentation (PSM 11) on the same generated raster and prepared model assets.
Both raw results and assessments are retained. PSM, full-page mode, scale and
embedded rendering DPI are recorded. PSM 3 remains the runtime default; PSM 11
is an unqualified challenger until actual hosted results establish its bounded
benefit. No text correction or fixture simplification is used to improve a
score. The [official Tesseract guidance][tesseract-quality] describes supported
segmentation choices and border-related recognition problems; it does not
establish that this challenger fixes the observed errors.

Path-scoped main pushes now exercise the same synthetic workflow so receiving
execution can be observed. The selected result must pass the new literal/cell
gate; its acceptance step has no report-only exception. Failed attempts and
step outcomes remain artifacts. The new candidate's hosted verification and
receiving evidence must be observed separately from the historical baseline.

The 20 December clean-main local baseline was attempted before editing.
Contracts, workflow lint, Python lint/format, isolated harness groups (12 and
16 tests), publisher tests (330), and the current-source scan passed. The
shared harness was terminated with exit -9 and Pyright exited 247; neither
has a completed success receipt. Rust installation was terminated and its
dependent checks remained failed. A separately owned full-history finding is
being addressed by [PR #449][privacy-adoption]. This OCR package does not
change that scanner or its review controls. Missing execution and inherited
holds cannot be converted into acceptance.

[tesseract-quality]: https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html
[privacy-adoption]: https://github.com/edithatogo/rare-venomics/pull/449

## 25 December — sparse-text rendering

The [20 December run][run] after PR #452 read both identifiers
with an extra leading I at 216 DPI in both modes. The [local review][review]
covers the same synthetic raster and the original scoring requirements.

| Local profile | Literals | Cells | Header flags |
| --- | --- | --- | --- |
| PSM 3 at 216 DPI | 4/6 | 7/9 | 2/3 |
| PSM 11 at 400 DPI | 6/6 | 9/9 | 2/3 |

R05-01 and R06-01 reproduced both scores and challenged the settings and
cell identities. R05-02 and R06-02 corrected the runtime documentation.
The larger render can cost more memory, but the measurement excludes
Tesseract's memory. R06-03 leaves hosted acceptance to the candidate and
receiving runs. We selected the resolution on this fixture. These results
give no estimate of accuracy on other documents.

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/50624402778
[review]: render-review-2026-12-25.json

## Existing owners and baseline

The [capability crosswalk][crosswalk] assigns document extraction to T01
original-study replay and V01.03, with source spans, adjudicated references,
error measurement and abstention. T08 supplies existing source and catalogue
conventions. This package references `T01.source_curation` and
`T08.api_catalogue` without changing their accepted scope or status.

The [molecular source replay][molecular] already checks original bytes,
extracts PDF text with `pdftotext -layout`, and enforces exact study-label
joins. Preserve that implementation and its results. CSV, XLSX, XML and JSON
remain native structured inputs; this increment does not rasterise them or
replace their readers.

The smallest new entry point is `scripts/document_intake.py`, with tests in
`scripts/tests/test_document_intake.py`. Optional model dependencies and
asset identities belong in `tools/document-intake/`. Keep model imports out
of the default verification path.

## Input and evidence contract

Use a bounded local manifest selecting known files. Verify each source's
declared length and SHA-256 before extraction. Hosted runs select only the
fixed synthetic controls. The workflow accepts no arbitrary public-data
file, URL, attachment or clinical record. Source eligibility, retained
output scope and document identity remain explicit in the local contract.
Existing source-specific and institutional determinations remain valid
within their recorded scope.

The initial controls are a fixed synthetic PDF with native text and a fixed
one-page raster document. They test actual route selection and output
contracts without introducing patient records. They do not stand in for a
representative scientific-document corpus.

Prefer native extraction when it supplies the required content. Invoke an
optional model explicitly for the raster control or a qualified extraction
gap. Finding some PDF text does not prove that every figure label, cell or
footnote was recovered. Do not silently convert a failed extraction into an
empty successful result.

Each attempted route must preserve:

- Input manifest, source content, code and runtime identities.
- Model and asset identities when a model was actually used.
- Original page and evidence location, with coordinate units stated.
- Literal recovered content separate from any normalized candidate field.
- Extraction route, exit status, failures, truncation and abstention.
- Actual elapsed time and available resource observations.
- Which evaluation dimensions were checked and which remain unmeasured.

Failed, timed-out and unavailable routes remain distinct from successful
extraction and from an admissible scientific observation. Missing fields,
unreadable content and ambiguous identifiers remain explicit. Model output
does not repair a missing source fact or grant publication permission.

## Qualification phases

### 1. Local contract and native functionality

Implement and exercise the manifest reader, exact-byte checks, finite
input/page limits, fixed synthetic controls and native-PDF route. Tests must
cover meaningful failure cases, including mismatched sources, unsupported
inputs, malformed manifests and incomplete outputs. Preserve the native
control's exact identifiers and values in its reference.

The runtime-independent tests should remain available to the existing
verification system. A successful unit test does not establish a successful
model installation or an actual model inference run.

### 2. Hosted native and Docling CPU execution

The standalone `.github/workflows/document-intake-qualification.yml`
provides path-scoped pull-request/main-push synthetic checks and manual dispatch
on
standard free `ubuntu-24.04` runners. Pull-request execution runs the fixed
native and Docling controls. Limit changed-path triggers to the adapter,
tests, runtime, workflow and qualification inputs.

Manual dispatch selects the fixed `native`, `docling` or `paddle` route.
It does not accept arbitrary public-data inputs. Paddle is manual only.
All routes use read-only contents permission and finite page, execution and
artifact limits. Preserve each attempt's exact source revision and failures.

Use an isolated locked Python 3.12 environment for Docling. The selected
design uses Heron layout and TableFormer table models. Heron's Apache-2.0
and TableFormer's CDLA-Permissive-2.0 terms are separate from Docling's MIT
software licence. Retain each selected model's notices and immutable asset
identities with the runtime. A package licence label must not substitute for
model-asset terms.

Record actual hosted native and Docling outputs, synthetic acceptance,
model-loading outcome,
resource observations and source-bound comparison results. A configured
workflow, downloaded model or synthetic contract check is not a hosted
inference receipt. Keep unsuccessful runs visible. The synthetic smoke does
not replace the existing installed-hook or required hosted checks.

### 3. Optional Paddle crop-recognition challenger

PaddleOCR-VL-1.8 CPU crop recognition is an optional comparison through its
own selected model/runtime identities and explicit manual execution. Its
input is the bounded synthetic image or qualified synthetic crop. It is not
automatically executed on pull requests.

Record whether the challenger actually ran. A passing crop-recognition
result does not qualify a full-page layout detector, full table pipeline or
the complete Paddle document stack. Its failures and resource requirements
do not inherit the native or Docling route's acceptance.

### 4. Real-source evaluation and later routing

The proposed follow-on evaluation needs actual eligible difficult documents.
A starting selection of 30-50 pages across distinct documents is an
engineering pilot target, not a validated sample size or an acquired corpus.
Identify real native-extraction failures before expanding model use.

Use source-separated development and evaluation documents with checked or
independently adjudicated reference content. Include native-text controls,
difficult tables and image-only material where actually available. Keep
pages from the same source together; synthetic success cannot establish
accuracy on this corpus.

Scientific extraction qualification and label-writing evaluation remain
separate follow-on work. The current package emits no issue labels, changes
no issue state and introduces no new scientific readiness condition.

## Measurement contract

| Dimension | Record separately |
| --- | --- |
| Native control | Expected identifiers and literal values; route, source ID. |
| Raster control | Recovered vs expected IDs/values; omissions and invented. |
| Table content | Cell values, row retention, header associations, footnotes. |
| Table structure | Detected regions, row/column structure vs reference. |
| Provenance | Correct source, page, region; explicit coordinate system. |
| Failure and abstention | Failed routes, incomplete output, unreadable. |
| Resources | Actual cold/warm runtime and observed memory or disk use. |

An identifier match is not a table-structure score. A recognizer that emits
only text cannot be credited with verified header/cell relationships. Report
unsupported or unmeasured table dimensions as such; do not count them as
passes. Likewise, an OCR confidence or token likelihood is not a calibrated
probability that a scientific field is correct.

Hold downstream validation and routing constant when comparing extraction
routes. This distinguishes information recovered by OCR from improvements
caused by changing the classifier. Report the actual corpus and denominator
for every metric. The synthetic checks qualify bounded functionality only.

## Ownership and receiving

The package owns its new adapter, tests, optional runtime, standalone workflow,
qualification directory and the small T01 index link. The package directory
is already discovered by the existing Conductor register; no second
register, status engine, publisher or scheduler is introduced.

The existing assurance and triage work retains `WP-ASSURANCE-01`, T00 and
A07 ownership. Any later connection should consume an inert, source-bound
extraction receipt at that existing observer boundary after a coordinated
path handoff. OCR output is evidence input, not an executable instruction or
an eligibility decision for another agent.

Apply the existing installed native hook, current hosted checks, independent
review and observed receiving-main requirements. Record implementation,
local execution, hosted execution and final receiving as distinct evidence.
Only actual acceptance and receiving evidence can close this bounded
package. No scientific milestone or earlier frozen result is promoted.

The existing [source-access record][source-access] and [effective
policy][policy] govern source-specific use. Current institutional rights are
received within their recorded scope; this package adds no blanket approval
hold. Private clinical narratives retain their approved environment and are
outside this public synthetic workflow. Eligible publication, if later
needed, remains with the existing trusted publisher and exact reviewed
selection.

[package]: ../../../conductor/work-packages/WP-DOCUMENT-INTAKE-QUAL-01.json
[dependencies]: ../../../conductor/dependencies.json
[crosswalk]: ../../../conductor/capability-crosswalk.md
[molecular]: ../../../scripts/molecular_replay.py
[source-access]: ../../source-access-ethics.md
[policy]: ../../../conductor/policy/current.md
