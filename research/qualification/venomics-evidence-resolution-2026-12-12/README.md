# Venomics evidence resolution

Date: 12 December 2026 (Australia/Brisbane). Work package:
`WP-VENOMICS-EVIDENCE-04`.

The owner requests further work on all four unresolved source questions:
early venom-immunotherapy export, QC and batch interpretation; Bothrops
quantitative abundance and biological units; Morbakka reference, sequence and
specimen context; and historical jellyfish records and event/person mapping.

This package recovers additional original evidence and executes four bounded
source qualifications. It also receives the preceding package's actual
main/Hub outcomes in [prior-package-receiving.json](prior-package-receiving.json).
Prior sources, frozen protocols, results and reviews remain unchanged.

## Early venom immunotherapy

The [early-VIT report](t06/README.md) links every one of the 187 GEO assays to
an ENA run through explicit experiment, BioSample and library identifiers.
Read totals are now assay-linked. Archive base/read ratios divide into 156
runs at 75 bases and 31 at 85; GEO describes a nominal 75 bp protocol throughout.
The 20 filename-prefix families each fall within one stratum, but their physical
batch meaning remains unverified. The anonymous published read-count array
matches 186 of 187 archive values as a multiset; no row order is inferred.

The public GitLab history and Zenodo contents are reconciled. They supply no
additional workspace or exact workbook-export history. The recovered i3Dare
download concerns CyTOF metadata and does not supply the missing RNA mapping.
Assay-linked RNA quality, eligibility/exclusion history, precision weights and
the deposited measurement scale remain unresolved.

The [prospective protocol](t06/prospective-protocol.md) specifies the analysis
choices and their prerequisites. The 12 complete Day 7 pairs yield 24 rows,
rank 16 from 18 design columns and eight residual degrees of freedom; Day 7
is estimable. Earlier 8-hour and 24-hour contrasts remain aliased. Algebraic
estimability does not settle measurement, QC or physical-batch interpretation.
Actual literature searches identify close prior and November 2026 work, so
the present contribution is a provenance/design audit. No gene response effect
or biological analysis is executed in this package.

## Bothrops quantitative proteomics

The [Bothrops source recovery](bothrops/README.md) receives the original
publisher's Supplementary Tables 1–3. Table 2 has 152 features, 16 source groups,
five labelled individual-animal columns and four distinct measurement blocks.
All 3,040 numeric cells are complete, finite and nonnegative. Exact feature and
animal axes are reconciled to the earlier source crosswalk.

The published quantitative export is therefore available. It is distinct from
the later PRIDE Comet search files. The ten technical labels and 30 technical
runs do not increase the five-animal count. Fractional exclusive-count values
are preserved without inventing an averaging formula. Table 3's pooled/four-
habitat caption, feature coverage and probability-threshold inconsistencies
remain recorded rather than silently corrected.

The [N0/N1 proposal](bothrops/n0-n1-proposal.json) defines a complete finite
published-column benchmark, with both protein measurement blocks kept separate.
It does not establish population, habitat, genotype, potency or clinical effects.
No new outcome family is executed in this source-resolution package. Original
supplements and complete extracted/adapted tables remain source-linked outside
public Git/Hub under their applicable terms.

## Morbakka reference and specimen context

The [Morbakka audit](morbakka/README.md) shows that all three accession-version
pairs are exact full reverse complements. This explains their changed sequence
digests. Chromosome 7 also has annotation changes that must retain their version
context; sequence orientation alone does not explain every feature annotation.

The original PDF confirms the chromosome 8 discrepancy: 702 bp and 61.3% AT in
the paper versus 2,083 bp and 64.3303% AT in both deposited orientations.
The annotated CDS is 663 bp. None of the 40 possible 702 bp windows containing
that complete CDS matches the paper's AT percentage. Those checks rule out
specific explanations without identifying an otherwise undocumented reference.

Original figure images resolve the swapped XML alternate descriptions and
identify the six-gene phylogeny's stated accession subset. The explicit
SRA-to-BioSample chain is recovered. The exact paper/reference mapping,
GenBank voucher alias and one-day collection-date difference remain unresolved.
The audit does not substitute inferred specimen identity or a timezone shift.

## Historical clinical sting records

The [clinical source audit](v01/README.md) recovers the actual official October
2017 archive through its historical catalogue locator. Its README documents
the original Excel-to-CSV conversion. The published CSV contains 265 source
records. Its source keys exactly equal the historical service keys, and all
occur in the 1,081-record expanded extract. Selected event-category/year/month
values agree across every shared key. This does not declare whole-row equality.

Three official CSIRO occurrence versions preserve the same 1,081 source keys.
Their `id`, `occurrenceID` and `catalogNumber` fields agree with the original
source-record identifier. Event/organism identifiers and individual counts are
blank, and `HumanObservation` describes an observation process. These fields
cannot establish a patient or independent-event denominator.

The native XLSX is still unavailable, as are an adjudicated record-to-event
crosswalk, a permitted repeated-person key and a release mapping for the report's
1,268 records. No clinical narrative, person-level table or individual
date/location analysis is included. The original CSV can be used within its
accepted source scope without waiting for workbook formatting equivalence.

## Review, execution and remaining evidence

[source-index.json](source-index.json) binds the source/protocol/qualification
files and independent reviews. [integration.json](integration.json) records
the exact integrated scope, decisions and remaining claims. Each stream has an
actual separate reviewer context; these are agent reviews rather than external
human peer review. The reviewers inspect original source bytes and independently
reconstruct the material source relationships.

The V01 review identified one real protocol deviation: initial malformed
controls reused source rows despite an invented-fixture rule. The repaired
controls use two invented rows under the observed schema; actual source
projection is separate. The initial identities, finding, repair and independent
replay remain in [the execution receipt](v01/execution.json) and review.
Other retained failures and source disagreements are not converted into passes.

[Verification before changes](verification-baseline.json) records 44 passing
Strict checks on the receiving base. Candidate/native and receiving evidence
are recorded separately; a baseline does not qualify changed code. No new
publisher, scheduler, dependency or numerical backend is introduced.

The [unsent clarification drafts](source-clarification-drafts.md) specify the
remaining author/custodian evidence for each source. They request existing
assay, animal, reference and de-identified event relationships. No third-party
message has been sent. Current-use institutional authority remains in force;
the remaining limits concern the named source and scientific claims.
