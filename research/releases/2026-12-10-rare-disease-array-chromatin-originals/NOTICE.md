# Reviewed array and reference chromatin originals — 10 December 2026

This source-preservation release contains four unchanged official public GEO
objects from three accessions. They were each completely received and hashed
through a bounded stream without retaining another local payload copy. The
future publisher must fetch the exact original again and verify the pinned
size/hash before upload. The qualification receipt is not a Hub publication
receipt, an analysis or a claim of local retained source preservation.

## Exact scope and attribution

- GSE152427: original ADNP matrix of signal intensities. This is an actual
  measurement file, distinct from the platform-reference-only RAW TAR that is
  not selected here. Associated source: PMID 32758449, DOI
  10.1016/j.ajhg.2020.07.003.
- GSE299394: original beta/detection table and the whole original array TAR. The
  observed TAR contains 34 IDAT gzip members and one GPL21145 platform reference
  gzip; all 35 streams passed complete gzip CRC checks. The platform member
  exactly matches the already independently qualified 169,013,044-byte GPL21145
  reference, SHA-256
  bcb11dc3de47b509864238ca2f2d24a505684624b4a18e362597756da6f3bea1. These are
  assay channels in an engineered-cell source, not 34 individuals.
- GSE301386: the whole original wild-type H1 CUT&RUN reference TAR. Its 15
  regular members have bigWig magic; no gzip or ancillary metadata member was
  observed. Five source targets have three labelled replicates each. This is
  reference chromatin occupancy, not a new patient cohort or mutant-rescue
  comparison.

GSE299394 and GSE301386 are linked to PMID 41456056, DOI
10.1186/s13072-025-00650-1. Their public source files are distinct from the
related GSE309381 RNA source. Cite each original study, accession, NCBI GEO and
exact file. Source landing pages are
<https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152427>,
<https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE299394> and
<https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE301386>.

## Source conditions and preserved boundaries

The GEO public-data use/distribution policy supplies affirmative source reuse
support while preserving contributor intellectual-property claims:
<https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html> and
<https://www.ncbi.nlm.nih.gov/geo/info/faq.html>. No contrary source/file
notice was identified in the inspected bounded materials. Do not infer a dataset
Creative Commons licence from an article or the repository code licence.
Original source bytes and embedded notices remain unchanged. Physical cell-line
provision terms and public molecular-data distribution are distinct questions.
The existing qualified GPL21145 reference comparison is reused, not a new
licence assigned to its contents.

No new demographic, diagnosis, variant, donor, family or patient linkage is
added; no individual scores or disease effects are derived. No archive member
was extracted onto the filesystem or executed. Original assay labels remain part
of the unchanged sources, so the files are not claimed to be anonymous. Format
integrity and source preservation do not constitute a complete PII assessment,
source-donor independence, scientific QC, design estimability, production
analytical qualification, N1 freeze or cohort admission.

The separate 13,139,374,080-byte GSE289158 H3K4me1 archive is not selected by
this release. Its first streaming attempt stopped at the actual 2 GB workspace
reserve after 1,577,058,304 bytes. That partial digest is not a complete source
pin. Its recorded failure remains separate and does not block these four
complete objects. No new experimental perturbation or clinical deployment is
part of this source-preservation scope.
