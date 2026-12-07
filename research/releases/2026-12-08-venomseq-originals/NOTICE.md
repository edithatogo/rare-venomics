# VenomSeq processed-count and metadata preservation

This release selects two previously acquired GSE126575 source objects:
the original aggregate processed-count gzip (3,039,015 bytes) and the
192-assay GEO metadata response (588,248 bytes). The exact source URLs,
download sizes and SHA-256 identities are retained from
`research/qualification/t06-input-readiness-2026-12-02.json` and
`research/qualification/t06-source-readiness-2026-12-02.json`.

## Attribution and source policy

Credit Joseph D. Romano and colleagues,
[Discovering Venom-Derived Drug Candidates Using Differential Gene Expression](https://doi.org/10.3390/toxins15070451),
and the [GSE126575 deposit](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575).

The [GEO disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html) and
[NCBI molecular-data policy](https://www.ncbi.nlm.nih.gov/home/about/policies/),
checked 8 December 2026, support public use and distribution while preserving
any contributor rights. The prior source review and inspected scope found
no contrary source-specific notice. Retain source attribution and NCBI's
disclaimer and copyright notice. This mirror does not assign the article's
CC BY licence or a public-domain dedication to every deposited object.
No NCBI or contributor endorsement is claimed.

## Exact source and analysis boundaries

The metadata object is the response retrieved on
2026-12-01 at 22:30:26 UTC from the exact `targ=gsm&form=text&view=brief`
query recorded in the manifest. Its storage name identifies that snapshot;
it is not an upstream filename. The endpoint is mutable. A changed response,
including a challenge page, must fail the existing size/hash pins and receive
a separately reviewed source revision rather than silently replace them.
The count gzip is preserved without decompression or content modification.

These are IMR-32 cell-culture assays, not 192 independent people or venom
animals. Paper/deposit replicate descriptions and biological independence
remain separate scientific questions. This release selects no sequencing
reads, duplicate count archive, author symbol map, model weights or analysis
outputs. It neither runs the proposed contrasts nor freezes scientific N1.
Completed preservation requires an immutable Hub commit and exact remote
read-back; this prepared manifest does not establish publication.
