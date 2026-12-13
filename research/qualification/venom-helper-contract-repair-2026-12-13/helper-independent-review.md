# Independent review of the V01 and T06 helper repair

**Disposition: accepted after bounded repairs for the exact synthetic
engineering code below.**
No unresolved code finding remains. Final merge, publication and receiving gates
are separate from this review and are not recorded as passed here.

This is one actual independent review agent (`/root/review_hf_publication`),
separate from production writer `root`. It is a proportional panel-v2 engineering
review, not a simulated panel or a claim of several independent expert reviewers.
The review covers code contracts and reproducibility governance; arithmetic review
is limited to invented known-effect fixtures. Clinical genetics, longitudinal
inference and assay validation are not applicable because no real-source study
or clinical decision was run.

## Exact reviewed candidate

Base: `e4dfae44617af87d648b42e8c19420913ae6b69c`.

Five-file snapshot SHA-256:
`ee719f20e70733a58d3ac5e13d7adf9952c360d9cf2810e7863ee38991c67eeb`.

| File | Bytes |
| --- | ---: |
| `scripts/v01_literature_audit.py` | 12054 |
| `scripts/t06_vit_day7_benchmark.py` | 11859 |
| `scripts/t06_toxicology_reference_audit.py` | 9360 |
| `scripts/tests/test_v01_literature_audit.py` | 6325 |
| `scripts/tests/test_t06_vit_day7_benchmark.py` | 10678 |

The JSON receipt includes each complete SHA-256 digest.

The unchanged direct-caller test was also run and is identified in the JSON
receipt. All six copied source/test files matched production after execution.
The JSON receipt additionally binds the three inspected README files, work-package
record and panel-v2 contract as they existed at review time.

## Findings and repairs

### H01: Decimal context and exponent behaviour — resolved

The initial focused suite passed all 16 tests, but additional invented-input
challenges exposed a substantive arithmetic contract defect. The helper copied
ambient Decimal exponent limits and traps while setting only precision and
rounding. Ordinary finite inputs could consequently return `Infinity` under a
caller context with `Emax=0` and the overflow trap disabled. Finite input
`1e9999999` could also return `Infinity`. Under the default context, a nonzero
invented delta `1e-9999999` became a reported zero difference with `n_zero=1`.

The sign-reversal control had a related problem: unary minus ran outside the
fixed context. At ambient precision 1, negating `0.75` rounded it and incorrectly
failed the otherwise correct control.

The production owner replaced the inherited arithmetic context with a fresh,
explicit precision-28 `ROUND_HALF_EVEN` context, `Emin=-999999`, `Emax=999999`,
and traps for invalid operations, division by zero, overflow and underflow.
Decimal exceptions now reject the fixture with `ValueError`; arithmetic results
also receive a finite-value check. The comparison uses exact `copy_negate`.
The updated documentation describes the finite policy. Independent re-execution
confirmed unchanged known-effect answers under hostile ambient settings and
clean rejection of extreme finite overflow and underflow inputs. The original
failures, initial code identities and recheck are retained.

### H02 and H03: Provenance wording — resolved

The generated V01 and toxicology README templates originally described observed
response hashes as “SHA-256-pinned HTTP requests.” They now describe HTTP
responses logged with observed SHA-256 digests. Correction notes distinguish
those digests from prospective expected-response pins while retaining the
historical receipt counts.

The T06 supersession note now accurately says “saved metadata and response
hashes.” It no longer implies that a full response-body archive was retained.
Both corrections were inspected in the exact final files.

## Supported behaviour and limits

The V01 pure decision consumes text only and recognizes one complete invented
sentence grammar. Its positive label is `synthetic_feature_pattern_match`.
Twelve independent unknown, missing, negated, historical, other-person,
contradictory and malformed-time variants abstained; the declared positive
example matched. This demonstrates the closed grammar. It does not establish
clinical extraction performance or an Irukandji diagnosis.

The T06 callable requires both CSV digests and parses the exact verified bytes.
It requires a baseline and Day7 assay for every declared person, unique assay
identifiers, an exact labelled matrix assay set, and the complete ordered gene
axis. Headers and row widths are closed. Seven additional malformed-input
challenges were rejected, including an incomplete extra person, duplicate assay
header, ragged quoted row, wrong visit case and nonfinite numeric input.
The legacy apparent-real-data entry rejected before any file read.

Independent invented differences `[4, -1]` produced mean and median `1.5`;
`[-3, -7]` produced mean and median `-5`, with the expected sign counts.
Committed tests also cover odd medians, column and sample permutations,
equal visits, sign reversal and deliberate wrong-mean mutation. These support
the stated engineering arithmetic only, within its finite precision policy.

The direct reference-audit caller still imports `verify_synthetic_controls`
and consumes the preserved three Boolean keys. Its mocked-provider tests pass.
The origin declaration on `summarize_synthetic_csv` cannot authenticate caller
bytes as synthetic or qualify a real workbook export.

## Actual verification

| Evidence | Observed outcome |
| --- | --- |
| Initial focused suite | 16 tests passed; additional findings remained |
| Initial independent groups | 8 passed, 2 failed |
| Initial supplementary probes | Underflow and oracle failures confirmed |
| Final focused suite | 18 tests passed, 0 failures, 0 errors |
| Final independent groups | 12 passed, 0 failed |
| Original JSON receipts | All 6 match the received base exactly |
| Protocol and independent study hold | Both match the received base |
| Production versus tested copies | All 6 unchanged after execution |

Runtime: Python 3.15.2 with Clang 23.1.3. The JSON records the full version.
Tests ran on byte-identical reviewer
copies with bytecode writing disabled. The committed focused suite had socket
connection APIs blocked and used mocked providers. Additional checks called
only pure or local-file functions. No real clinical, eAtlas, PGx or GSE240503
source input was read, and no network source retrieval was performed.

The first runner exited successfully to preserve its results despite failed
check groups. Its check outcomes, not the process exit alone, governed the
initial hold. All final check groups passed. Actual commands, complete group
outcomes, hashes and original failure manifestations are in the JSON receipt.

## Remaining boundary

The narrow demonstration and public metadata sample do not establish clinical
validation, biological novelty or systematic-review coverage. The original
real-source scientific-value and admission decisions remain unchanged.

The qualification receipts were still being assembled by the production owner.
This review does not certify their final freeze, installed native-hook replay,
hosted/privacy/coverage checks, remote blob readback, receiving main or publication.
Those gates must be completed and recorded separately; no majority or engineering
pass overrides an unknown mandatory gate. Any subsequent change to the bound
decision, arithmetic, validation or interface code needs an affected recheck.

Machine-readable review: `helper-independent-review.json`.
SHA-256: `178aacfd2744718cad752abfc743f53520fba1f36324fbe42dae5f8533fe6e91`.
