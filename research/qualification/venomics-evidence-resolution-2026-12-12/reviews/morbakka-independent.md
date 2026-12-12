# Independent review: Morbakka source reconciliation

**Accepted as a bounded source and annotation audit.** The seven reviewed
author files and their exact hashes are recorded in
[morbakka-independent.json](morbakka-independent.json). This is independent
review of the current author package, not independent biological replication
or a new acquisition of the source organisms.

## Replay and independent checks

I verified all 22 original source identities and the seven frozen author-file
identities. The source audit replay under CPython 3.12.16 is byte-identical to
the committed [sequence audit](../morbakka/sequence-audit.json), including its
SHA256. All six source/annotation control groups pass. The author separately
records its production replay under CPython 3.15.2.

A separate extraction of the original GenBank bases reproduces all three
whole-record reverse-complement equalities. Equality in the original orientation
and plain reversal fail. Independent integer base counts and decimal rounding
also reproduce the chromosome 8 result: 2,083 bases with 1,340 AT bases, against
the printed 702 bases and 61.3% AT. The first seven chromosome length/composition
pairs agree at the paper's precision. The published and deposited totals differ
by 1,381 bases, entirely on chromosome 8.

All 40 windows containing the complete annotated CDS have between 437 and
442 AT bases out of 702, so none matches the printed AT percentage. Ten other
windows match the percentage but do not identify the paper's sequence. An
independent per-base endpoint comparison yields one direct terminal base and
zero inverted terminal bases. These checks remain limited to exact matches
anchored at both deposited ends; imperfect or internal repeats were not tested.

## Annotations and original figures

The source feature coordinates support exact orientation-only transforms for
the ribosomal feature and chromosome 8 coding feature. Chromosome 7 changes
additional annotation content: one coding endpoint extends one nominal position
beyond the orientation-only map, and the other coding annotation changes both
coordinates and protein version. Fuzzy spans remain nominal coordinates.

One wording nuance is nonblocking. Both old and current `orf314` locations are
forward in their respective records. The new `46..354` annotation differs from
the orientation-only expectation `complement(3..239)`. The README's phrase about
strand/context is correct only in that relative sense; it should not be read
as a literal plus-to-minus label switch.

I verified the provider MD5 checksums for the original PDF, two figure images
and supplement. PDF text and a visual check of page 2 confirm the printed
chromosome 8 numbers. The original Figure 2 is the tree and names only the
three stated accessions from this study. Figure 3 is the genome map. The XML
alternate descriptions are swapped, as the author records. Map labels do not
establish functional equivalence or identify exact reference-file versions.
The source supplement still supplies a coverage image without the raw reference
or alignment arrays needed to resolve the discrepancy.

## Specimen and date limits

The original NCBI/ENA records support the run-to-experiment-to-sample-to-project
chain and paired-end genomic WGS context. The reported spots and bases are
archive metadata; no reads were processed. The article's DNA alias is explicitly
associated with its sample alias, but the separate GenBank voucher has no
verified alias crosswalk in these sources.

The two source date formats are both supported by the official conventions.
Normalizing them preserves a one-day difference. No collection time or timezone
is supplied, so a timezone explanation would be invented. The BioProject's
partial six-chromosome description is another source representation, not a
demonstrated intermediate explaining the paper's 702-base reference. Empty
provider searches are correctly limited to the exact queries and acquisition
time.

The [author qualification](../morbakka/qualification.json) therefore makes the
right acceptance distinction: several specific explanations are falsified,
while exact reference identity and voucher/date reconciliation remain open.
No biological comparison, animal independence, toxin function or scientific
admission follows from this audit. No author file or earlier receipt was changed.

## Contract metadata amendment

On 12 December 2026, this receipt was mapped to the required agentic panel v2
fields. The actual independent reviewer covered proportional assay-science,
bioinformatics and reproducibility-governance checks (R03, R05 and R06). These
role tags do not imply separate additional specialist agents. Structured
findings distinguish accepted source checks, the held reference/specimen claims,
and the nonblocking orientation-wording observation.

The original JSON is retained outside Git at its original SHA256, recorded in
the amended JSON. The original Markdown is retained alongside it. All earlier
substantive review content remains in this receipt. No source rerun, new source
claim, author-file change or substantive acceptance change occurred.
