# Independent T06 source and protocol review

**Decision: accept the source qualification; admit no new response analysis.**
The actual source replay and independent checks support the reported accession
joins, archive metadata, public code history and categorical-design results.
There is no source-acceptance repair request. Alternative A is technically
computable, but its additional scientific value is not established.
Alternative B retains concrete measurement and QC gates.

This review covers the seven exact author-frozen files listed, with their
sizes and SHA-256 identities, in [the JSON review](t06-independent.json).
The reviewer did not author or modify those T06 files. The reviewed
qualification and exact replay both have SHA-256:

```text
13cd8032383e31599c50c937560805b6d4b0f8203fae5141e2ae861e83e1487b
```

## Checks actually performed

All seven candidate identities and all 30 required original-source identities
were verified. The source-only qualifier was replayed, including its positive
join control and six rejection controls. The resulting JSON equals the frozen
qualification exactly.

A separate implementation parsed the SOFT metadata and ENA TSV, checked the
three explicit source keys, read the anonymous supplement array with openpyxl,
and calculated exact design ranks using Fraction Gaussian elimination. It did
not use the candidate's numerical helpers for these independent calculations.
ZIP contents, Git blob hashes, public history and XML metadata were also
checked independently. Nine saved literature responses match their recorded
hashes and sizes.

| Check | Independent result |
| --- | --- |
| Explicit GEO/ENA assay joins | 187 unique, three agreeing keys |
| Archive bases/read strata | 156 at 75; 31 at 85 |
| Homogeneous filename-prefix families | 20 of 20 |
| Anonymous read-array intersection | 186 of 187 values |
| Published minus archive read total | 1,892,855 |
| Complete Day7 pairs | 12 people, 24 rows, six prefixes |
| Complete-pair design | 18 columns; rank 16; nuisance rank 15 |
| Complete-pair residual degrees of freedom | 8 |
| Day7 contrast | Estimable |
| Full VAP design | 52 rows; 27 columns; rank 25 |
| Full VAP early contrasts | 8h and 24h not estimable |
| Current public code tree | All 38 archive files match |
| Public history | Five commits; initial tree is README only |
| Tableau package | 21 members, one extract, 37 worksheets |

The representative experiment XML establishes single-library layout. Its run
XML supplies base and spot counts whose ratios corroborate the 75/85 metadata
strata. This is not an inspection of actual FASTQ read lengths. Likewise, the
Tableau check concerns datasource XML only. A case-insensitive check also found
no RNA, RIN, GSM or SRX tokens there; extract rows were not inspected.

The code archive's earlier three complete trees differ from the received
archive only in README. That result is bounded to the public branch and saved
API pages. It does not establish the contents of private or deleted history.
The archived scripts are inert source evidence; none was executed.

## Interpretation and attempted falsification

The strongest competing interpretation is that Day7 estimability and the
near-complete read-count overlap are sufficient to accept the expression
workbook as a calibrated biological response matrix. The new evidence does
not establish that conclusion. The keys identify assays, depth describes an
archive property, the multiset lacks an individual correspondence, and rank
describes the design. None identifies the workbook's exact export object,
transformation, feature mapping or relevant precision weights.

The unmatched read count also prevents claiming exact equivalence of the two
arrays. No row order or person match was inferred. The 188 script slots and
39-person demographic roster are code constructions; they do not supersede
the 187 assays and 38 people observed in GEO. Published sorting, staining and
extraction exclusions supply context, without an assay-specific exclusion
ledger.

The new archive strata demonstrate technical information within author
prefixes. They do not establish the physical meaning of those prefixes.
Replacing the prefixes with only the two read-length strata would alter the
technical model and cannot be justified merely by improved estimability.

## N0 and the proposed alternatives

The saved searches support a source-provenance and reproducibility contribution.
The original paper and its same-study preprint are not independent cohorts.
An independent current primary-source check confirmed the
[November 2026 preprint](https://www.medrxiv.org/content/10.64898/2026.11.19.26368471v1)
and its reported nine wasp-allergic participants at baseline, Day7 and six
months, with five controls. It remains a preprint, and its primary page states
that data are available on request. No replication dataset was received or
admitted. Direct page opening failed; indexed primary retrieval and the
received official API provided the checked evidence.

### Alternative A: do not execute in this increment

The proposed differences in uninterpreted source units are mathematically
well defined. The reviewer is not declaring a computational, permission or
infrastructure blocker. The problem is scientific value: per-gene means,
medians and sign counts have no specified independent numerical reference and
do not resolve the export, measurement or technical-QC question. They would
produce an opaque change table without testing an additional reproducibility
claim. The completed source/design audit already supplies the useful result.

Retain the proposal without calculating its table. Future admission would need
a concrete additional validation target, an independently checkable expected
result, a justified interpretation in source units and an explicit output
scope. A stable source-file hash alone does not establish that value.

### Alternative B: retain the biological-analysis hold

The minimum unmet measurement gate is an exact matrix-to-export contract,
including transformation, feature mapping and applicable precision weights,
or a prospectively qualified new measurement pipeline from raw reads. The
public code history does not establish that binding.

The eventual analysis also needs assay-linked eligibility/QC or a defensible
source-supported all-assay acceptance contract, a justified technical model,
and exact post-QC estimability. The complete feature family, model and
multiplicity rule must be independently accepted in N1 before effects are
calculated. Source-supported alternatives can satisfy these gates; private
information or author contact is not mandated by this review.

An estimable longitudinal association would still not identify treatment
causality, efficacy or a general clinical prediction model.

## Boundaries of this review

This is an independent check of received original bytes, not a claim that every
source was freshly downloaded again. The earlier immutable full-workbook
qualification is reused; the reviewer did not newly inspect all 3.5 million
expression cells or calculate gene effects. No raw sequencing reads, Hyper
extract rows, participant-level outputs or downloaded study scripts were
processed. Central integration and receiving gates remain with the root task.

## Review-schema amendment

The receiving review required the repository's agentic-panel v2 fields. This
metadata amendment supplies the exact candidate revision, actual reviewer roles,
structured findings, evidence references and adversarial dispositions. One real
independent reviewer covered the relevant roles; no additional disciplinary
reviewers or source runs are claimed. The evidence and scientific decisions
above are unchanged.

The original JSON and Markdown are retained privately. Their SHA-256 identities
are recorded in the JSON amendment history. The original JSON hash was:

```text
d03de971ed17d47c4dff9b31004b500ef1dee4bc2e1c7085b45b0673e28afe9d
```

The original Markdown hash was:

```text
32a47e30167393b5cd70f74895ba93ca53a1e47a31f17c764a200ae373bd0a8a
```

## Independent formatting recheck

The author formatted only the T06 qualifier with pinned Ruff 0.15.13 on
Python 3.15.2. The reviewer independently confirmed identical abstract syntax
trees and unchanged identities for the other five author files. The updated
qualification differs only in its qualifier hash.

The current qualifier replay and all seven controls passed on Python 3.15.2,
as did isolated lint and formatting checks. Its output is byte-identical to
the current qualification. No external acquisition or independent numerical
analysis was repeated. The retained separate source/design calculations remain
applicable to unchanged inputs and logic. Scientific decisions are unchanged.

The original candidate code and output identities, original review, intermediate
v2 review and this recheck are preserved in the JSON lineage and private review
history. The current reviewed qualifier SHA-256 is:

```text
635b8eaaa8e0f97f272491902cac189a80e1c6faa194adf1d5548c512c51178e
```
