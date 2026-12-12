# Independent T06 source and design review

**Decision: accepted for source qualification only.** The actual-source replay
matches the candidate qualification exactly. A separately written SOFT/OOXML
parser and exact-rational rank reconstruction reproduce its reported metadata,
design and panel-fidelity findings. No repair was required before this bounded
acceptance.

Exact reviewed hashes and the evidence breakdown are in [the review
JSON](t06-independent.json). The candidate's [source
register](../t06/source-objects.json),
[qualification](../t06/qualification.json), [checker](../t06/qualify.py) and
[interpretation](../t06/README.md) retain the underlying scope and limitations.

## Work actually performed

The reviewer independently hashed all nine original local sources, totaling
70,145,399 bytes. The five provider MD5 values match both the actual original
bytes and the official PMC manifest. The full candidate audit was then executed
in memory using its four hash-pinned repository helpers. Its complete JSON
output exactly equals the candidate qualification. Its two estimability controls
and three source-fidelity controls also pass.

A second reconstruction did not call the candidate's metadata parser, workbook
parser or rank helper. It parsed the full GSM SOFT, rebuilt all source
group/person/time/batch records, parsed the original workbooks while preserving
Decimal tokens, and used Fraction Gaussian elimination. It checked estimability
through both an appended contrast row and the rank change after dropping the
relevant time column. Redundant full-batch coding gave the same answers. No
outcome model was fitted.

The authors' R code was read only as inert ZIP text. Its original
filename-splitting and metadata-naming statements identify the prefix as the
author's batch convention. This observation does not establish extraction or
library-preparation batch assignments.

## Exact design conclusion

All 187 source-labelled assays have distinct names and distinct person/time
pairs, with a baseline present for every included source-labelled person.

P/T means person/time rank; P/B/T means person/author-batch/time rank. Residual
degrees of freedom (df) refer to the model including author batch.

| Group | Assays | People | Batches | P/T | P/B/T | df |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Venom allergy | 52 | 14 | 11 | 17/17 | 25/27 | 27 |
| Healthy controls | 70 | 10 | 14 | 16/16 | 29/29 | 41 |
| Pollen allergy | 65 | 14 | 12 | 18/18 | 29/29 | 36 |

The venom nuisance design has rank 24. Its three time indicators add just one
independent dimension.

The last column tests estimability with person and author batch included.

| Venom contrast | Complete pairs | Same-batch pairs | Estimable |
| --- | ---: | ---: | --- |
| 8 h versus baseline | 14 | 0 | No |
| 24 h versus baseline | 12 | 0 | No |
| Day 7 versus baseline | 12 | 3 | Yes, algebraically |

Independent integer-vector checks confirm the cause: the venom 8-hour indicator
is exactly the sum of its three exclusive author-batch indicators; the 24-hour
indicator is exactly the sum of its two exclusive author-batch indicators. This
is not a numerical rank threshold or reference-level artifact. Having complete
longitudinal pairs does not identify separate time and batch coefficients when
those indicators are aliased.

The healthy and pollen designs are full rank under their own group-specific
coding. Borrowing a common batch effect from those groups would introduce
another scientific/model assumption. It is not a repair already validated by
this source audit.

**Day 7 estimability does not admit a scientific analysis.** Exact export
identity, technical-QC joins, source-stage missingness and the meaning of the
author's batch assignments remain unresolved.

## Published-panel correspondence

The independently parsed source workbook has 12 worksheets, 37 ZIP members,
18,130 populated cells and no formula cells. Its anonymous QC arrays contain 201
RIN values, 201 RNA-concentration values and 187 read counts. These counts do
not supply assay identifiers or a valid row-order join.

The source section headers and gene/group/time labels support the 25
RNA-expression panels over 20 genes. The independent reconstruction reproduced
all 111 panel/time families and all 1,311 source cells in the qualifier's
comparison, including every reported exact, rounded, count and sorted-difference
result.

Eleven families, all BCL3, match exactly. Sixty-three match at six decimals,
including those eleven. The five venom baseline panels for SOCS3, S1PR1, JAK1,
STAT3 and SLC29A1 contain 13 source values versus 14 GEO values. The numerical
and selection differences remain unresolved. The six-decimal comparison is a
diagnostic and cannot establish exact export identity.

Sorted multiset comparisons establish no participant correspondence. Neither a
missing observation nor a person's sex was inferred from source row positions.
The published figure subset is being audited for source fidelity, not adopted as
an outcome-selected analysis family.

## Strongest alternatives and retained boundaries

The review tried to overturn the proposed design conclusion through an
independently parsed design, exact arithmetic, two estimability criteria and
alternative batch coding. The early venom aliases persisted. It also tested
whether rounding would explain complete source correspondence; the exact and
count mismatches defeat that interpretation.

All five candidate files were checked against the original donor and assay
tokens; none were present. Outputs contain aggregates and gene/group/time
fidelity summaries, not individual expression arrays or raw identifiers. The
original workbook remains person-level published source material and is not
automatically eligible for redistribution merely because it lacks assay IDs.

The reviewer checked actual local originals and their provider-manifest
relationship. This is not a claim of a second network download of the complete
source set. It is also not a new source publication, scientific freeze, response
analysis, native-hook result, current Strict result or receiving-main result.
Those gates remain separate.

The integrated README presentation was subsequently rechecked against the
reviewed source candidate. Shorter table labels retain the same facts in
adjacent prose, and its directory-relative commands resolve to the same
repository root. The documented self-test command passed from that directory.
The qualifier and three source/qualification JSON files remain byte-identical;
the JSON review records both README identities.
