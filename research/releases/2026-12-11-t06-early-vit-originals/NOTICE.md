# GSE240503 and SysTACT source attribution and reuse

This release preserves selected public originals and scientific metadata for
[GSE240503](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503),
[BioProject PRJNA1003930](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1003930),
the associated article and the authors' linked code deposit. It is a source
acquisition and qualification release. It does not admit a new response model.

## GEO workbook and metadata

Attribute the submitting investigators, accession and original article:
Pogorelov and colleagues, Nature Communications (2024),
[DOI 10.1038/s41467-024-54684-2](https://doi.org/10.1038/s41467-024-54684-2).
The [NCBI public molecular-data policy](https://www.ncbi.nlm.nih.gov/home/about/policies/)
places no NCBI use/distribution restriction while retaining contributor
intellectual-property qualifications. No accession-specific Creative Commons
licence is asserted for the GEO workbook or records.

The 45,365,446-byte processed workbook is retained unchanged. The public GEO
text files are explicitly **derived scientific metadata projections**, not
the original HTTP responses. Only eight unnecessary submitter contact headers
per record were removed. All remaining lines and line endings are retained
byte-for-byte. The projector and exact original/projection hashes document
this transformation; original responses remain privately retained unchanged.
No new person-labelled response table or cross-study linkage was created.

## Original article XML

The exact Europe PMC full-text XML of **PMC11599746** is retained under its
explicit [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) terms.
Attribute the authors, article and source. Original copyright, licence text,
author attribution and credit lines are preserved. Third-party material is
included only under the article's applicable credit-line conditions; no
independent licence is granted to excluded third-party images or software.

## Original code archive

The official [Zenodo record 13926742](https://doi.org/10.5281/zenodo.13926742)
describes the open **Analysis Scripts for SysTACT** deposit under **CC BY 4.0**.
Its complete `systact-code.zip` archive is retained unchanged, with the
provider's MD5 and an independently computed SHA256. The README inside the
archive says the code is available under the **MIT License**. Both source
statements are preserved; this release does not silently select a replacement
licence or manufacture a missing licence document. Attribution, the original
archive and a declared scientific projection of the record accompany the
mirror. The projection retains the exact original response hash, credited
creators, licence/access description and file identities, while omitting
account-owner identifiers, usage statistics and service metadata. Third-party
package licences remain separate.

The archive was inspected as source text only. No downloaded R, shell or other
source script was executed or imported. Static inspection can establish what
the archived scripts say, but it does not prove those scripts produced every
deposited workbook cell or supply absent input data, processing objects or
sample-level batch maps.

## Separate restricted material and scientific limits

The paper describes a separate restricted raw CyTOF request route for academic
non-commercial research. Those files were not acquired, requested or mirrored.
Public RNA-seq access does not grant CyTOF access or extend its reuse rights.
Supplement locators and failed public access attempts are evidence of access
status, not a claim that the supplementary files were obtained.

The deposited RNA-seq subset contains 187 assays from 38 source-labelled people,
with repeated visits and group-specific visit codes. These are sorted CD4 Th2
cells, distinct from the GSE92866 whole-blood study. The processed workbook has
continuous negative and positive values and cannot be treated as raw counts.
Exact export provenance, available weights/counts, missingness and full batch
structure remain source-specific design questions.

This release adds no people to another cohort, supplies no animal–patient link,
and establishes no natural-envenomation, clinical efficacy, causal, population
or inherited-susceptibility result. The Hub's `license: other` and earlier
source-specific notices remain in force.
