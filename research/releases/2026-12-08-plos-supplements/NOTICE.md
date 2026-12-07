# PLOS article supplement preservation

This release preserves the two original XLSX supporting files S1 and S2 for
DOI `10.1371/journal.pntd.0012072`. Their total size is 1,183,612 bytes.
Complete downloads on 8 December 2026 Australia/Brisbane matched the exact
size and SHA-256 previously recorded in
`research/qualification/t06-input-readiness-2026-12-02.json`.
The original workbook content is unchanged. The manifest records the
publisher links, the fixed official mirror URLs and the storage names.

## Author attribution and licence

Brasileiro-Martins LM, Cavalcante SA, Nascimento TP, Silva-Neto AV,
Mariano Santos MD, Camillo-Andrade AC, et al. (2024). *Urinary proteomics
reveals biological processes related to acute kidney injury in Bothrops
atrox envenomings*. PLOS Neglected Tropical Diseases 18(3): e0012072.
[Article DOI](https://doi.org/10.1371/journal.pntd.0012072).
Copyright 2024 Brasileiro-Martins and colleagues.

The [publisher article](https://journals.plos.org/plosntds/article?id=10.1371/journal.pntd.0012072)
explicitly links S1 and S2 as XLSX supporting information and applies
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The current
[PLOS licensing policy](https://journals.plos.org/plosntds/s/licenses-and-copyright)
permits reuse with author and original-source attribution. Preserve this
attribution, the licence link and any notices within the unchanged files.
No author, publisher or institutional endorsement is implied.

Supporting-file identifiers:

- [S1](https://doi.org/10.1371/journal.pntd.0012072.s001).
- [S2](https://doi.org/10.1371/journal.pntd.0012072.s002).

## Official source route and frozen snapshot

Both original PLOS download links returned HTTP 302 on the acquisition
attempt. The existing downloader rejected those redirects. Their locations
were expiring signed object URLs; no signature or credential value is
retained and no redirect policy was relaxed.

The official NCBI DOI converter identifies PMID 38536893 and PMCID
PMC11020875. Following the documented
[PMC Article Datasets cloud service](https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/),
the [version 1 metadata](https://pmc-oa-opendata.s3.amazonaws.com/PMC11020875.1/PMC11020875.1.json)
explicitly lists both XLSX files, declares CC BY and supplies their MD5s.
Normal anonymous downloads from these two literal source URLs returned
HTTP 200 through the existing publisher. Each complete file matched its
original SHA-256 and size, the provider MD5 and its ZIP CRC.

Acknowledge NIH NLM NCBI PubMed Central Article Datasets as the mirror
source, accessed 8 December 2026. This is a frozen snapshot and may not
reflect later source updates. No NLM, NIH or HHS endorsement is implied;
no logos or wordmarks are included. The original author and publisher
attribution remains applicable.

## Release and scientific scope

Only the two named public article supplements are selected. This release
contains no PRIDE SEARCH or RAW objects and does not resolve the held
SEARCH selector or the separate PXD003403 source. The acquisition receipt is
`research/qualification/acquisition-admission-2026-12-08/plos-supplements-acquisition.json`.

Byte preservation adds no scientific consumer. Participant identity,
technical replicate linkage, missingness, assay interpretation and
analysis-specific admission remain with their existing scientific tracks.
No workbook cells were transformed, no numerical analysis was performed,
and no clinical or molecular claim is promoted by this transfer. Completed
Hub publication still requires its own immutable commit and remote read-back.
