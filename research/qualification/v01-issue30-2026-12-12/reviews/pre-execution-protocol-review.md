# Independent V01 pre-execution protocol review

Date: 12 December 2026 (Australia/Brisbane).
Reviewer: `v01_acceptance_audit`, actual independent agent.
Repository source: `2d911eb5244b5a973a4a065752ddb5bd63de6590`.

## Decision

Accept the exact 3,471-byte protocol for bounded private structural execution.
Its SHA-256 is
`fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267`.
This review read source metadata and staged code, not clinical rows or source
narratives, and did not execute the real-source comparison.

The original CSV identity and all 46 headers match the independent header-only
receipt. The expanded identity, all 51 headers, row total and source-category
counts match the already received source profile. The exact header union retains
`REFERENCE` and `PUBLIC_REFERENCE` as distinct fields. Schema absence remains
separate from a blank field. Any nonempty placeholder, negation or zero remains
present without interpretation.

## Material scope

The question concerns literal availability across published source versions,
matched source records and expanded-only records. It does not estimate clinical
missingness, symptoms, outcomes, treatment effects or extraction accuracy. It
establishes no event/person identity, reporting-origin label or original workbook
equivalence. The current-use institutional determination is already received;
this bounded extension does not require that confirmation again.

The four prespecified segments contain 265, 1,081, 265 and 816 source records.
There is no category-conditioned field-presence table and therefore no published
one-record historical-salp presence vector. Whole-source category counts are
separate existing structural facts. No identifiers, row fingerprints, examples,
lengths, individual dates or geographic/demographic value subgroups are allowed.
The integrator must independently review the actual aggregate projection before
public release; this decision does not pre-accept unseen output.

## Implementation finding before execution

The staging code inspected initially retained only presence booleans and checked
overall event-type counts. It could not check event-type equality on shared keys,
as requested by the integrator. Swapping two allowed types can preserve the
marginal counts. This finding was sent to the integrator and code contributor
before real-source execution.

Resolve it by privately retaining the closed event category for the exact-key
comparison, rejecting mismatches generically and testing an invented swapped-type
case. Alternatively, remove any claim of this newly executed check and explicitly
bind the earlier exact-source category comparison. The protocol's byte identity
and source selection are not defective; no real-source discrepancy is alleged.

## Receiving checks

Require each cohort's three state counts to sum to its source-record denominator,
each shared nine-cell transition table to sum to 265, corresponding marginals to
agree, and each expanded state count to equal shared plus additional counts.
Raw source values must not appear in failure messages. Freeze the documentary
question and scope before execution and retain all fields and transitions,
including decreases, blanks and unchanged counts.

The clinical extraction baseline and broader issue #30 remain incomplete.
Existing invented-fixture software qualification and the separately admitted
Chinese/Bothrops results cannot replace those source-specific requirements.
