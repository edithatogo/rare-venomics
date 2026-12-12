# Issue #30: source completeness and clinical-study reconciliation

Date: 12 December 2026 (Australia/Brisbane).

This package completes the original-to-expanded documentation comparison and
extends the three requested Cairns studies from abstract-level to primary
full-text reconciliation. It preserves the broader issue's remaining event,
person and independently annotated extraction requirements. Repository tests
and separately admitted Chinese/Bothrops/AIHW results do not satisfy those
Irukandji requirements.

## What was compared

The recovered original published CSV contains **265 records and 46 fields**;
the expanded CSV contains **1,081 records and 51 fields**. These exact source
versions share all 265 original keys, with 816 expanded-only keys. The
historical service's 48-field representation is a separate input. Workbook
properties remain unknown because the native XLSX is unavailable, but the
provider's conversion README supports this published-CSV comparison.

The [header audit](header-audit.json) identifies 45 common names, original-only
`REFERENCE`, and six expanded-only names. `BLOOD_PRESSURE` is the actual CSV
name; the map dictionary's trailing `L` is not an actual column. Similar names
remain distinct unless their equivalence is separately established.

The [protocol](protocol.json), [prospective method](protocol-method.md) and
[decision](prospective-decision.json) precede execution. Independent review found
and repaired a shared-key event-category validation gap before source execution.
The complete output reports all 52 union headers, all four source partitions,
three states and nine paired transitions. A column absent from a schema differs
from a blank cell. Every nonblank literal, including a placeholder, negation or
zero, counts as present; no clinical meaning is inferred.

## Documentation availability

The following counts are nonblank literals among **all source records** in each
partition. They are not numbers of patients with the named clinical finding.
The complete family, including unchanged fields, schema absences and zero
cells, is retained in the [aggregate result](presence-result.json).
The shared, added and total columns refer to the expanded extract.

| Exact field | Original (265) | Shared (265) | Added (816) | Total (1,081) |
| --- | ---: | ---: | ---: | ---: |
| `EVENT_COMMENTS` | 107 | 106 | 509 | 615 |
| `PATIENT_COMMENTS` | 76 | 78 | 244 | 322 |
| `HOSPITAL` | 15 | 17 | 145 | 162 |
| `RETRIEVAL` | Column absent | 2 | 117 | 119 |
| `TIME_TO_ONSET` | 15 | 15 | 39 | 54 |
| `PATIENT_CONDITION` | 20 | 21 | 102 | 123 |
| `BLOOD_PRESSURE` | 13 | 13 | 34 | 47 |
| `TREATMENT` | 24 | 24 | 30 | 54 |
| `DISCHARGED` | 8 | 8 | 25 | 33 |
| `ONGOING_SYMPTOMS` | 3 | 3 | 6 | 9 |
| `CURATOR` | 263 | 263 | 816 | 1,079 |
| `REFERENCE` | 262 | Column absent | Column absent | Column absent |
| `PUBLIC_REFERENCE` | Column absent | 262 | 815 | 1,077 |

The larger extract adds many records, while matched-record availability changes
are limited and include losses. Equal counts in differently named reference
fields do not prove a rename or equal content. Nonblank hospital or transport
fields do not identify reporting origins or first-contact sequences.

### Complete matched-record blankness changes

Twelve of the 45 common-name fields change literal presence. The other 33 have
unchanged presence vectors; their actual values were not compared by this audit.
All changes below concern the same 265 source keys.

| Field | Blank to literal | Literal to blank |
| --- | ---: | ---: |
| `EVENT_COMMENTS` | 0 | 1 |
| `EVENT_RECORDED` | 0 | 82 |
| `HOSPITAL` | 2 | 0 |
| `LOCATION_COMMENTS` | 12 | 0 |
| `NAUSEA_VOMITING` | 1 | 0 |
| `NUMBER_STINGS` | 1 | 0 |
| `PATIENT_COMMENTS` | 2 | 0 |
| `PATIENT_CONDITION` | 1 | 0 |
| `SITE_INFO` | 1 | 0 |
| `STING_SITE_BODY` | 1 | 0 |
| `STING_SITE_REPORTED` | 1 | 0 |
| `TIME` | 119 | 0 |

Across common fields there are 141 blank-to-literal cells and 83
literal-to-blank cells. These are cells, not distinct records or clinical
information gains. The [earlier timing
audit](../venomics-curation-2026-12-11/v01/README.md) shows why a nonblank clock
cannot be treated as a precise event time. This package does not reinterpret
those clocks or overwrite their earlier qualification.

## Primary publications and reporting

The [primary-study reconciliation](primary-publication-reconciliation.json)
records source populations, case definitions, reported reuse, care transitions,
measurement denominators and exact source locations. The [acquisition
receipt](primary-publication-acquisition.json) distinguishes retrieved PDF bytes
from searchable publisher text and preserves failed direct downloads.
[Visual verification](primary-visual-verification.json) binds the selected
published table checks to the actual PDF. No full articles or case vignettes
are redistributed here.

The evidence supports study-level overlap decisions. It supplies neither a
publication-to-`CSIRO_ID` mapping nor an independently adjudicated shared-person
roster. Do not pool these series as independent cohorts. CINEX is used to
structure subsequent extraction reporting; checklist completion does not
validate an extractor. STROBE/RECORD apply when an admitted observational or
routinely collected clinical-data study is undertaken; this source audit does
not claim clinical-study compliance.

## Acceptance and next action

The [acceptance matrix](acceptance.json) distinguishes completed source work
from remaining clinical requirements. The [annotation handoff](annotation-handoff.md)
specifies the minimum evidence needed to use the existing deterministic
baseline and evaluator on real eligible records. It creates no new framework,
model dependency, authority or clinical result.

Keep issue #30 open until its event/report reconciliation and independent
clinical extraction validation are accepted, or the investigator explicitly
concludes the remaining scientific question. The unavailable native workbook
does not block supported analysis of the received CSVs. A record count, a
nonblank text cell or a passing code test cannot supply a missing person/event
denominator or adjudicated reference label.

## Reproduction and delivery evidence

The [local execution receipt](execution.json) binds the code, prospective
protocol, two original CSVs and full aggregate output. Use stable copies outside
the repository; the exact digests are in the independently reviewed protocol.
The [independent reconstruction](reviews/independent-reconstruction.json)
reproduced the entire result with a separate implementation: 624 state counts,
468 paired transition cells and 208 fractions. The subsequent
[public-aggregate review](reviews/public-aggregate-review.json) accepts the
exact output with its source attribution and metadata. The original execution
receipt's pending-acceptance flag remains unchanged as historical evidence.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/v01_source_presence.py \
  --protocol research/qualification/v01-issue30-2026-12-12/protocol.json \
  --expected-protocol-sha256 \
    fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267 \
  --original-csv /approved/source/original.csv \
  --expanded-csv /approved/source/expanded.csv
```

Preserve the accompanying source [attribution, disclaimer, privacy conditions
and complete original/expanded metadata](source-notice.md).
No source rows, patient text, event/person keys, record fingerprints or
category-conditioned presence vectors are included in the public output.
Private structural execution, reviewed aggregate disclosure, full code
qualification and clinical acceptance remain separate evidence records.
