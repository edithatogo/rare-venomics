# Two fixed investigation TXT diagnostics

**30 December 2026.** Both strict screens remain incomplete. The
[hosted counts](#hosted-counts-on-30-december-2026) reached the end of
each file. Neither investigation file is cleared for publication.

## Original design

This inactive increment diagnoses the two retained incomplete contact screens
without changing the original parser's acceptance rules. It reuses the existing
study reader, download helper, temporary-file handling and manual study job.

## Exact source boundary

| Fixed recovery slot | Source | Original bytes |
| --- | --- | ---: |
| r36 | MTBLS9306 | 14,967 |
| r153 | MTBLS5430 | 18,996 |
| Total | Two investigation TXT records | 33,963 |

Both originals already match the provider's SHA-256 and earlier measured
identities. The 26 December contact review received the same bytes and ordinary
marker counts, but returned `contact_review_incomplete: 1` for both. That result
does not identify which parser branch caused the incomplete screen. The earlier
16 contact fields and six populated fields per file remain historical
observations; they do not replace the stricter result.

The [fixed contract](contract.json) binds seven existing evidence documents,
the complete original recovery ordering, both provider identities and the
actual initial, earlier and stricter per-file receipts. It contains no source
filename, URL, contact value or literal notice. The reader resolves only the
two existing fixed routes after the source and evidence checks succeed.

## Added diagnostic

The optional text diagnostic reports a finite reason and anonymous shape
counts: consumed rows, blank rows, first/last/minimum/maximum widths, recognized
ISA contact-label counts and whether the scan reached the end. A failed early
branch explicitly limits those counts to consumed rows. No later rows are
silently treated as inspected.

The ordinary `contact_review_incomplete`, contact counts, byte identity and
email/local-path/notice/restricted marker counts remain separate fields.
Existing callers omit the optional argument and receive their previous
results. A diagnostic job can succeed while the original contact-structure
result remains incomplete: its success means the reason was received, not
that the parser accepted the layout or the file was cleared for publication.

These are investigation metadata for reviewed public nonhuman studies under
the declared EMBL-EBI Terms of Use. Researcher or operator contact roles are
distinct from participant information. Aggregate role and marker counts do
not establish whose values are present, interpret a notice or exclude unknown
participant information. The source-specific disclosure and notice questions
remain open. There is no new consent or author-permission prerequisite.

## Existing hosted route and bounds

The manual choice `inspect_investigation_contacts` defaults to `disabled`.
Its only other choices are `all`, `r36` and `r153`. It reuses the existing
`public-study-check` job and its two-way matrix, read-only permissions,
55-minute job limit and aggregate receipt upload. It is mutually exclusive
with the other study, ZIP and article modes. The other seven jobs and all
22 earlier manual inputs remain unchanged; the workflow has 23 inputs.

The CLI adds `--investigation-contact-diagnostics` to an existing fixed
`--batch r36` or `--batch r153` request. It rejects every other selector.
The normal recovery and article/ZIP modes remain available with their original
defaults.

Each job permits one fixed original, a 60-second request timeout and one retry.
A real 180-second alarm bounds source selection, transfer and parsing; final
cleanup and bounded source-after checks occur after that alarm is restored.
The existing 2 GB free-space reserve and no-redirect transport remain.
The diagnostic uses its own fixed batch ID, so the unchanged helper restarts
from an empty temporary file after an eligible error and never requests a Range.
Its dedicated non-OSError deadline bypasses the helper's retry handler.
The receipt is limited by the existing 512 KiB writer. Every path retains
numeric transfer observations and cleanup outcomes. A source change or cleanup
failure prevents an accepted diagnostic receipt.

## Validation and receiving

The focused suite authors 24 ordinary functional cases: exact retained joins,
default-result equivalence, distinct incomplete reasons, blank versus absent
cells, fixed selection, actual identity failures, before/after source checks,
deadline restoration, cleanup and workflow boundaries. Synthetic receiving
fixtures replace external transport and the source environment; the real
measurement, document parser and final acceptance run in those authored cases.
The real fixed-contract join is tested separately without provider requests.
Three cases use the actual download helper with synthetic responses: the TXT
alarm interrupts a partial transfer without a retry; an ordinary interrupted
transfer restarts without Range; and the existing article/ZIP RuntimeError
alarms also bypass retries. Their handlers and earlier cases remain unchanged.

Normal existing harness discovery finds the new `test_*.py` file. Repository
Ruff, the existing applicable typing scope, full hosted Strict checks and the
native staged replay remain required. No project code or tests were run during
preparation. The [source review](source-review.json) records actual source-only
review separately from future execution.

Current-main receiving must precede any live selector run. Actual diagnostic
receipts then require independent interpretation before a later source-specific
decision. This increment changes no release, publisher selection, held file,
scientific admission or complete-backup claim.

## Preparation correction

The original seven-path draft is retained in commit
`79cfa98e0df1b35365d5adf6ac4803b0a76fceaf`. Its initial source-only review
preceded discovery of two interactions with the unchanged download helper:
`TimeoutError` was retryable, and the inherited study batch ID enabled Range
resumption. This corrective successor changes only the new TXT deadline and
batch selection, their contract and focused evidence. The prepared article and
ZIP handlers already use dedicated RuntimeError subclasses and need no runtime
change. Neither draft has executed or received an original.

## Hosted observations and follow-up on 29 December

Both [pinned investigations](../t09-source-integration-2026-12-27/study-checks-2026-12-29.md)
matched the previous byte identities. The strict screen consumed 23 rows in
each file, stopping at a person field with no value cell. The strict result
remains incomplete.

Only that reason enables a second streaming pass over the same verified
temporary file. It counts recognised first-column person fields with no value
cell, only blank cells or at least one populated cell. A parse, encoding or
NUL error marks a partial scan. Neither labels nor values enter the receipt.
Even a full second pass leaves the original reason, counters, disclosure
decision and hosting hold intact. The same wall alarm covers both passes.

## Hosted counts on 30 December 2026

[Run 52661764625](https://github.com/edithatogo/rare-venomics/actions/runs/52661764625)
verified both files and reported cleanup. Each strict screen stopped at
row 23 on a person field without a value cell. A second pass counted
recognised person fields until the end of each file.

| Batch | Bytes | Second pass rows | Missing cell | Blank | Populated |
| --- | ---: | ---: | ---: | ---: | ---: |
| `r36` | 14,967 | 97 | 8 | 2 | 6 |
| `r153` | 18,996 | 97 | 8 | 2 | 6 |

These counts describe rows. They cannot establish how many people are
named or whether the contents may be shared. Both original screens and
both disclosure holds remain in force. The
[combined record](../t09-source-integration-2026-12-27/study-bronze-2026-12-30.json)
uses counts and receipt identifiers only for these files. The
[ZIP comparisons](../mtbls9306-zip-members-2026-12-27/README.md)
cover a different set of objects.
