# Source-specific reuse and attribution

This Hub repository publishes selected original public datasets, factual
metadata and explicitly scoped engineering/reference evidence through reviewed
release manifests. Availability is recorded per immutable release. PRIDE
proteomics source files and controlled EGA companion files are not selected.
This notice does not assign one new licence to third-party source artifacts.

## Published metadata

The Silver catalogue is a factual, allowlisted transformation of official NCBI
E-utilities/GEO SOFT and PRIDE REST metadata. Cite the original repositories,
accession identifiers and linked studies. Source API URLs, retrieval timestamps,
byte counts and response SHA-256 values are recorded in each dated catalogue
snapshot's `requests.jsonl` , including `silver/catalogue/2026-11-22/` and the
registered `silver/catalogue/2026-12-08/` refresh. Full raw API response bodies,
contacts, unrestricted clinical text and individual twin phenotypes are not
republished.

PRIDE PXD003403 currently declares **EBI terms of use** through its API. Its
factual metadata entry is included; a retrospective CC0 licence is not asserted.
`metadata/dataset-rights.json` retains source-specific evidence and unresolved
questions. Catalogue inclusion does not expand rights to an upstream file.

## Selected GEO originals and source receipts

GEO's stated public-data use/distribution policy supports reuse while preserving
source-owner claims:
[disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html) and
[FAQ](https://www.ncbi.nlm.nih.gov/geo/info/faq.html) , reviewed 22 November
2026. The local checks found no source-specific distribution prohibition in the
inspected metadata/archive scope. This is not a public-domain declaration or an
assertion of an exclusive licence.

- GSE97362: [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362) ;
  Butcher et al.,
  [DOI 10.1016/j.ajhg.2017.04.004](https://doi.org/10.1016/j.ajhg.2017.04.004) .
- GSE116300: [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)
  ; [DOI 10.1038/s41431-017-0023-0](https://doi.org/10.1038/s41431-017-0023-0) .
- GSE218186: [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186)
  ; publication identifiers are retained in the catalogue and rights register.

The original archives include source-supplied Illumina platform/manifest files.
Their names, headers and attribution are preserved in the unmodified originals;
they are not relicensed by this project. A separate journal-article licence does
not automatically describe its GEO files. No article full text is included in
this metadata publication.

Original project documentation and source manifests may be reused with
attribution to Rare Omics Atlas and their cited sources. That permission does
not broaden third-party dataset terms or imply clinical validation. Byte-level
publication checks and local source checks are distinct from a later study's
scientific and institutional admission.

## Additional registered source releases

The `2026-12-08-cpic-change-history` release selects only CPIC v1.61.0's pinned
`data.tsv` and `LICENSE.md` , at source revision
`bb3fe1ff0513e1bd3aac396ef273ccfeb1601137` , under its CC0-1.0 notice. Retain
that original licence and source attribution. This decision does not assign
rights to every CPIC-related workbook or a different source.

The `2026-12-08-lysosomal-engineered` release identifies thirteen exact Zenodo
workbook objects with their original CC BY 4.0 source notices, creators, record
identifiers and hashes. Preserve the release attribution and the source terms on
every original. A source file's availability and reuse permission do not
establish biological independence, method acceptance or clinical relevance.

The `2026-12-08-t07-synthetic` release contains project-generated invented
engineering fixtures; it does not contain human records. Generated result
bundles retain their originating input manifests and separate
engineering/scientific/publication status. Original project code is Apache-2.0
at the corresponding GitHub revision. That code licence does not relicense
third-party data, ontology assets or scientific articles.

## Additional original and reference preservation

`2026-12-08-cpic-diplotypes` selects fifteen exactly identified CPIC-curated
workbook editions under the
[official CPIC-specific terms](https://www.clinpgx.org/page/cpicLicensing) ,
checked 8 December 2026. The
[pharmacogene table description](https://www.clinpgx.org/page/pgxGeneRef)
identifies these CPIC guideline resources. CPIC-curated content is CC0-1.0;
retain attribution, URL, access date and edition. This does not determine
general ClinPGx/PharmGKB/PharmVar rights. The unresolved provider identity
1405723 is excluded. No CPIC logo or endorsement is included. Consult current
source guidelines for their actual clinical scope; preservation is not
prescribing advice.

`2026-12-08-lysosomal-additional` retains five exact additional CC BY 4.0 Zenodo
workbooks from records 13905094 and 19193703. `2026-12-08-cellosaurus-reference`
retains an existing minimised version 57.0 public reference projection under CC
BY 4.0, with SIB/Cellosaurus attribution in its notice. Neither source
establishes independent cultures, specimens or clinical cohorts.

`2026-12-08-venomseq-originals` retains the exact public GSE126575 counts and
metadata under the source-specific GEO policy and existing review; no blanket
Creative Commons licence is invented. `2026-12-08-skin-supplement` retains the
original ZIP accompanying Alsolaiss and colleagues, DOI 10.3390/toxins16060276,
under its documented CC BY 4.0 article/supplement scope. Preserve each release
notice, original source bytes and applicable terms. Scientific processing and
admission remain separate.

## PLOS supporting workbooks and refreshed catalogue

`2026-12-08-plos-supplements` selects only supporting workbooks S1 and S2 of
Brasileiro-Martins LM, Cavalcante SA, Nascimento TP, et al. (2024), *Urinary
proteomics reveals biological processes related to acute kidney injury in
Bothrops atrox envenomings*, PLOS Neglected Tropical Diseases 18(3): e0012072,
[DOI 10.1371/journal.pntd.0012072](https://doi.org/10.1371/journal.pntd.0012072)
. Copyright © 2024 Brasileiro-Martins et al.; CC BY 4.0 as stated by the article
and publisher. Original workbook bytes and author/source attribution are
retained in the release notice. This selection does not include the separate
PXD041548 SEARCH or RAW files and does not resolve PXD003403 legacy rights.

`2026-12-08-catalogue-refresh` retains only five exact factual projection
outputs from the verified December acquisition. The same source-specific
metadata boundaries above apply. It excludes raw response bodies, contacts and
unrestricted clinical text, and does not relicense linked original files or
admit a scientific cohort.

## 11 December 2026 — independent venomics sources

V01 clinical/aggregate, V02 animal and T06 host-response streams have
independent research routes and explicit shared linkage. Original source
preservation does not admit scientific inference.

- **`2026-12-11-v01-public-sources`**: Selected source scope: Corrected
  author-deidentified North-West China v2.0 release and original AVIP JATS
  published tables.
- **`2026-12-11-v02-animal-originals`**: Selected source scope: Morbakka and
  Alatina genomes, Alatina transcriptome/supporting data, Bothrops paired source
  tables and Chironex measured-venom supplements.
- **`2026-12-11-t06-response-originals`**: Selected source scope: Four
  additional GEO host-response studies: GSE248215, GSE334138, GSE287744 and
  GSE92866.

Exact identities, attribution and limits are in each release NOTICE and
manifest. The public clinical files were independently reviewed at their exact
source version; this is not permission to publish private clinical records or
unrestricted EHR narratives. The corrected116-patient release overlaps the
original68-patient dataset. Shifted dates, animal species and treatment
comparisons retain source limitations. GenBank/GEO objects retain NCBI
contributor-rights qualifications; no universal CC0 licence applies. Article
supplements retain their source-specific CC BY4.0/CC0 terms as documented.

### LOINC notice for the clinical laboratory catalogue

This material contains content from LOINC (<http://loinc.org>). LOINC is
copyright © Regenstrief Institute, Inc. and the Logical Observation Identifiers
Names and Codes (LOINC) Committee and is available at no cost under the license
at <http://loinc.org/license>. LOINC® is a registered United States trademark of
Regenstrief Institute, Inc.
