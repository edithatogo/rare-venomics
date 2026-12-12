---
pretty_name: Rare Omics Atlas — source datasets and experiment evidence
license: other
license_name: rare-omics-source-specific
license_link: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/LICENSES.md
tags:
- methylation
- rare-disease
- genomics
- metadata
- provenance
- venomics
- envenomation
- host-response
language:
- en
viewer: false
---

# Rare Omics Atlas

This dataset holds source-bound public data and research engineering evidence
for [Rare Venomics](https://github.com/edithatogo/rare-venomics). Exact release
manifests, source provenance and immutable Hub revisions identify each retained
snapshot. Original project code is Apache-2.0; dataset and third-party rights
remain source-specific in [LICENSES.md](LICENSES.md).

## Release inventory

The initial 29-accession catalogue was published at
`3f1cb8e64d8e31e7e40773441ba6266714569d05`. The four reviewed V01 public
metadata/aggregate objects plus manifest and provenance were published through
the native Trusted Publisher at `f1d26042e9b1c4d087b84ef709ba5bbab3811e94`.
Their original manifests and receipts remain unchanged.

The reviewed pipeline registers the following additional releases. A
registration describes the selected files; actual availability requires their
manifest, provenance and objects at the immutable revision being consumed.
Failed or partial acquisition is retained in execution receipts.

- **`2026-12-08-geo-originals`**: Registered artifacts: Exact GSE97362,
  GSE116300 and GSE218186 original archives; Layer and scope: Bronze, original
  public source bytes.
- **`2026-12-08-t07-synthetic`**: Registered artifacts: 28 invented TSVs,
  receiving contract and notice; Layer and scope: Bronze, synthetic engineering
  inputs.
- **`2026-12-08-cpic-change-history`**: Registered artifacts: Pinned CPIC
  v1.61.0 change history, licence and notice; Layer and scope: Bronze, public
  reference.
- **`2026-12-08-lysosomal-engineered`**: Registered artifacts: Thirteen pinned
  engineered-cell-line workbooks and attribution; Layer and scope: Bronze,
  original public source bytes.
- **`2026-12-08-lysosomal-additional`**: Registered artifacts: Five further
  exact Zenodo workbooks and source attribution; Layer and scope: Bronze,
  engineered-model originals; shared measurement families remain dependent.
- **`2026-12-08-cellosaurus-reference`**: Registered artifacts: Exact minimised
  Cellosaurus version-57.0 reference projection; Layer and scope: Bronze
  reference, no inferred culture or specimen identity.
- **`2026-12-08-cpic-diplotypes`**: Registered artifacts: Fifteen CPIC-curated
  diplotype workbooks, edition 2026-10-26; Layer and scope: Bronze reference
  under CPIC-specific CC0 terms; unresolved provider ID 1405723 excluded.
- **`2026-12-08-venomseq-originals`**: Registered artifacts: Exact GSE126575
  processed counts and 192-assay metadata response; Layer and scope: Bronze,
  IMR-32 source deposit; no analysis admission.
- **`2026-12-08-skin-supplement`**: Registered artifacts: Original attributed
  article supplement ZIP; Layer and scope: Bronze source document, no clinical
  or numerical response inference.
- **`2026-12-08-plos-supplements`**: Registered artifacts: Two original PLOS
  supporting workbooks for DOI 10.1371/journal.pntd.0012072; Layer and scope:
  Bronze source documents under CC BY 4.0; separate proteomics SEARCH/RAW files
  remain unselected.
- **`2026-12-08-catalogue-refresh`**: Registered artifacts: Five exact
  allowlisted factual outputs from the December catalogue refresh; Layer and
  scope: Silver metadata; no raw API cache or scientific sample admission.
- **`gold/experiments/`**: Registered artifacts: Complete cell outcomes, run
  evidence, typed interpretation and human report; Layer and scope: Gold,
  explicitly scoped engineering/reference evidence.

Input release records live under `releases/<release_id>/`. Generated evidence
uses `gold/experiments/<experiment_id>/<analysis_id>/output-manifest.json` and
includes every allowed output's size and SHA-256. Input content, code, plan and
applicable gates determine analysis identity. Output publication does not
trigger another analysis of itself. Scientific Silver matrices and scientific
Gold acceptance remain governed by the consuming protocol.

## Public catalogue

The preserved November snapshot at `silver/catalogue/2026-11-22/` contains
`datasets.jsonl` , `assays.jsonl` ,
`files.jsonl`, `requests.jsonl` and `summary.json`. The catalogue covers
28 GEO series and one PRIDE project: 2,532 series–GSM memberships,
2,465 distinct GEO assay accessions and 4,514 source-declared file records.
SuperSeries/subseries repeat assays; these are not independent participant or
cohort counts. Catalogue inclusion and source URLs do not establish a mirrored
file or an admitted scientific sample.

The refreshed snapshot is registered at `silver/catalogue/2026-12-08/` with the
same five allowlisted table names. Its actual 7 December UTC acquisition
(8 December Brisbane) completed all 114 requests across 29 accessions, with zero
failed requests. The existing catalogue adapter receives this newer snapshot
under its own manifest and analysis identity; the November release is retained.
The fresh tables still describe 2,532 memberships, 2,465 distinct assays and
4,514 source-declared file records. They do not supply the original files.

## Original GEO sources

- **GSE97362**: Source archive:
  [GEO original](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar)
  ; Manifest bytes: 2,181,539,840.
- **GSE116300**: Source archive:
  [GEO original](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE116nnn/GSE116300/suppl/GSE116300_RAW.tar)
  ; Manifest bytes: 565,248,000.
- **GSE218186**: Source archive:
  [GEO original](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE218nnn/GSE218186/suppl/GSE218186_RAW.tar)
  ; Manifest bytes: 1,082,193,920.

These originals contain 341 red/green IDAT pairs, including controls and other
diagnoses, plus source annotations. They do not represent 341 independent
affected participants. Historical local receipts remain under `metadata/`;
the new source-bound release supplies separate publication evidence. Preserve
the complete original archives and their embedded notices.

## Use and interpretation

Use the official Hub client with an immutable `revision`, then verify the
selected release manifest and object hashes. Source metadata, byte integrity,
method qualification and scientific admission are separate observations.
The synthetic receiver preserves tested regions, insufficient coverage and
coordinate-conflict holds; a null result is not a negative biological result.

Raw API responses with contacts or unrestricted text, controlled EGA companion
data and PRIDE proteomics source files are outside these registered releases.
Clinical events and patient narratives are not admitted by this pipeline.
Disease annotations and reference knowledge are not observed patient features.

The
[reviewed configuration and extension guide](https://github.com/edithatogo/rare-venomics/tree/main/research/experiments)
record the intended graph, finite factor plans, source dispositions and existing
Conductor prerequisites. Later refinements retain earlier results and use new
definitions rather than changing a frozen result in place.

The owner confirmed on 8 December 2026 that an institutional determination
exists and current use may continue. The repository records that current-use
prerequisite as complete; exact source identity, biological independence,
prospective QC and scientific protocol admission remain separately assessed.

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
