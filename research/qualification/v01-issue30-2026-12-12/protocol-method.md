# V01 original-to-expanded documentation audit

Date: 12 December 2026 (Australia/Brisbane).

## Question and boundary fixed before execution

For the exact published October 2017 and November 2018 CSV files, what literal
field availability differs because of schema changes, changed availability in
the same source records, or additional source records?

This is a finite-source documentation and feasibility audit under issue #30.
It is not a clinical missingness model, an extraction benchmark, a comparison of
independent patient cohorts or a clinical N1 admission. The current-use
institutional determination is already received. The selected exact public
sources retain their established private handling and source-specific terms.

The executable contract is `protocol.json`, 3,471 bytes, SHA-256
`fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267`.
It was assembled from previously received metadata and the header-only audit,
before examining any new row-level presence result. The independent protocol
review and actual execution receipt must establish that ordering. Subsequent
changes require an explicit amendment; never replace this contract to make an
unexpected result pass.

## Inputs and units

- Original published CSV: 117,462 bytes, 265 records, 46 exact header names,
  SHA-256 `6bcae337a48217149f217455d656a77fa1c40b671102eeca817ce5ebc3dde42f`.
- Expanded published CSV: 523,416 bytes, 1,081 records, 51 exact header names,
  SHA-256 `df52a028be50de80035cfceda427716b56c0ffaaeb4caa65606a77b44af7f61d`.
- Both inputs use the previously observed lossless CP1252 decoding. The provider
  has not independently declared that encoding.
- `CSIRO_ID`, after exterior-whitespace trimming only, joins source records.
  All 265 original keys must occur in the expanded input; 816 additional keys
  are expected. Reject missing, duplicate or unexpected keys. A key is neither
  a person identifier nor an independently adjudicated event identifier.
- Validate exact source event-type counts and equality for every shared key.
  Keep the closed category enum privately for this check only. Category totals
  remain the previously received source categories; no category-conditioned
  field-availability vectors are released.

Original XLSX cell types, formulas, formatting and hidden sheets are outside this
CSV comparison. The absence of those workbook bytes does not block this exact
published-table question. The historical service representation remains a
separate source rather than a substitute for the recovered original CSV.

## Complete predeclared field family

Use the union of all 52 exact header names. There are 45 shared names, one
original-only name (`REFERENCE`) and six expanded-only names (`DATE_RANGE`,
`EXACT_DATE`, `EXACT_TIME`, `PUBLIC_REFERENCE`, `RETRIEVAL`, `TIME_REPORTED`).
Do not alias `REFERENCE` to `PUBLIC_REFERENCE`, or infer equivalent semantics
from similar names. Dictionary-name discrepancies do not silently rename CSV
columns.

For each field, distinguish three states:

1. `absent_column`: the exact header does not exist in that source schema.
2. `present_blank`: the header exists, but the cell is empty after Python string
   exterior-whitespace trimming.
3. `present_literal`: any other cell, including zero, `unknown`, `N/A`, negation
   or a placeholder. No semantic parsing or clinical interpretation occurs.

Retain all fields and zero cells. The source family is not selected after seeing
which changes appear interesting. A newly introduced column is a schema change,
not proof that an original observation has been recovered.

## Comparisons and conservation checks

Report four broad source-record partitions: original (265), expanded total
(1,081), expanded shared (265) and expanded additional (816). For each field
and partition report all three state counts and their denominators. Undefined
fractions in synthetic zero-row controls remain null.

For the 265 matched source records, report all nine original-to-expanded state
transitions for each field. Do not publish record-level transition vectors.
Require each field's state counts to sum to its partition denominator; each
transition matrix must sum to 265; its marginals must equal the corresponding
original and expanded-shared counts; and expanded-total counts must equal
expanded-shared plus expanded-additional counts for every field and state.

Do not treat before/after source versions as independent cohorts. Do not fit
clinical effects, test significance, impute values, infer missingness mechanisms
or estimate population incidence. Do not pool eAtlas with published hospital
series without a separately qualified membership/overlap decision.

## Privacy and disclosure

Parse original values only to determine presence; discard them immediately.
Retain keys and permitted event categories privately only as required for exact
joins and consistency checks. Reject input failures with generic messages that
contain no source values. Do not log patient text, record IDs, examples, value
lengths, row hashes, names, individual dates or coordinates. No source snippets,
category-conditioned presence cube or demographic/geographic cross-tab is part
of the output. In particular, no one-record historical salp stratum is emitted.

An independent reviewer must examine the complete aggregate projection before
it enters public Git. This protocol does not itself authorise a new raw-source
mirror, public narratives, model processing or third-party communication. The
existing full accompanying attribution, disclaimer and privacy conditions remain
authoritative.

## Verification and interpretation

Use invented fixtures to establish source-pin rejection, strict duplicate-free
protocol JSON, schema/row validation, exact joins, category consistency,
blank/absent distinctions and all conservation identities. Include malformed
inputs and a two-record category swap that preserves overall category totals.
Do not use real source rows as synthetic fixtures.

Bind executed code, protocol, source files and complete output by byte length
and SHA-256. Record actual commands, execution time, errors and amendments.
Require independent aggregate reconstruction and review before reporting the
comparison. Full repository verification and actual installed-hook qualification
remain separate engineering requirements.

This audit supplies reproducible documentation coverage for issue #30's existing
source-reconciliation question. It is not claimed as a novel clinical discovery
or a standalone publication. The prospective decision is to continue only
questions supported by exact source units and field semantics; hold person/event
comparisons pending an adjudicated crosswalk, and hold narrative extraction
acceptance pending independently annotated source spans and a locked evaluation.
Preserve all unchanged, depleted and unavailable fields as well as gains.
