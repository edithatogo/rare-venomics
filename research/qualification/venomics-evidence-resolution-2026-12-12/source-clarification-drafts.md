# Source clarification requests

Prepared 12 December 2026. **Unsent drafts.** These requests identify the
remaining source evidence after the public recovery and qualification work.
They do not request names or identifiable patient records. Each recipient is
the corresponding author or dataset custodian identified by the linked source;
an address and exact message must be checked before any authorised contact.

## Early venom immunotherapy

Recipient: corresponding author/data custodian for
[GSE240503 and the SYSTACT study](https://doi.org/10.1038/s41467-024-54684-2).

Subject: GSE240503 processed export and assay provenance clarification

We are preparing a source-bound reproducibility assessment of GSE240503. We
have received the deposited workbook, article supplements and public code
history, and linked all 187 GEO assays to ENA runs through explicit experiment,
BioSample and library identifiers. We would appreciate the following evidence
to interpret the deposited expression values and longitudinal design correctly:

1. The exact saved object and export command that produced
   `GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx`,
   including the transformation, feature mapping, library sizes, normalization
   factors and relevant precision weights. A versioned count/measurement export
   and its processing history would also be useful if the saved object is
   unavailable.
2. A de-identified assay-keyed QC and eligibility table using existing GEO/SRA
   identifiers: collection, sorting, extraction, library and sequencing status;
   exclusion reason; RNA quality; mapping and read-quality measures. We found
   anonymous RNA-quality arrays but cannot assign their rows to assays.
3. The physical meaning of each filename-prefix group and the relationship
   between those groups and preparation/sequencing batches. ENA base/read ratios
   are 75 for 156 runs and 85 for 31, whereas GEO describes a 75 bp protocol.
   Is this a source-metadata, trimming or sequencing difference?
4. Reconciliation of the script's 188 slots/39-person roster with the deposited
   187 assays/38 people, and of scheduled but absent visits. Please distinguish
   uncollected, failed, excluded and unavailable samples where recorded.
5. The mapping, if retained, for the anonymous published read-count array. Its
   multiset agrees with 186 of 187 ENA values, with one differing value.

Our metadata audit finds that the recorded person/prefix design aliases the
8-hour and 24-hour contrasts. Day 7 is estimable in the 12 complete pairs, but
we have not calculated biological effects from an assumed measurement scale.
An explanation or a versioned correction is as useful as an additional file.

## Bothrops proteomics

Recipient: corresponding author/data custodian for
[Amazonas et al. (2018)](https://doi.org/10.1016/j.jprot.2018.03.032).

Subject: Supplementary Table 2 aggregation and sample provenance

We have recovered the original Supplementary Tables 1–3. Table 2 contains
152 features and four blocks of five columns labelled ATXF24, ATXF30, ATXF31,
ATXO15 and ATXO16. The numeric cells are complete and the feature axis agrees
with Table 1. To preserve the intended measurement and biological units, could
you clarify:

1. How preparations and technical injections were combined for the normalized
   total and exclusive spectral-count columns, including the normalization
   formula and treatment of missing detections. Of 760 exclusive-count cells,
   127 are fractional halves; we have preserved them without inferring an
   averaging rule.
2. Whether each Table 2 column represents one individual's venom throughout
   processing, and an explicit map from preparations/injections to that column.
3. The Table 3 caption's pooled-venom/four-habitat/86-isoform description versus
   its 94 feature sheets and individual-coded Rep03/Rep04 labels. The main
   article describes five individuals from two sites. Is there a corrected
   caption or a different underlying analysis for that workbook?
4. The feature-name aliases and representative-spectrum selection: Table 2's
   positive `BATXSVSP15` has no corresponding Table 3 sheet after the documented
   provisional name reconciliation. Twenty-five probability cells also do not
   meet the caption's literal greater-than-0.99 statement. We have not removed
   source values on that basis.
5. The relationship, if any, between the 2018 Scaffold-derived tables and the
   2023 PatternLab/Comet processing in PXD043541. We currently treat them as
   distinct processing representations.

A source-linked response or corrected export is sufficient. The acquired
supplements are being used for bounded scholarly qualification; their full
tables have not been publicly mirrored by this work.

## Morbakka reference context

Recipient: corresponding author/sequence submitter for the
[Morbakka mitochondrial report](https://doi.org/10.1080/23802359.2026.2657115).

Subject: Morbakka reference, voucher and collection-date reconciliation

We have checked the original article PDF and figures, deposited accession
versions, BioProject and linked SRA/BioSample records. Three accession-version
pairs are exact full reverse complements. The remaining questions concern
reference identity and specimen provenance:

1. Could you provide the exact chromosome 8 reference used for Table 1 and
   Figure S1, or identify a correction? The article gives 702 bp and 61.3% AT;
   both inspected versions of PV987729 have 2,083 bp and 64.3303% AT. Its CYTB
   interval is 663 bp. No 702 bp window containing that entire interval matches
   the reported AT percentage.
2. Please identify the reference FASTA/versions and alignment/depth inputs used
   for the chromosome table, genome map, coverage figure and six-gene phylogeny.
   The BioProject describes a distinct partial six-chromosome representation;
   if this relates to the eight chromosomes in the article, an explicit mapping
   or correction would clarify the relationship.
3. Are GenBank voucher `MJU-CUB-MVDNA`, BioSample alias `MJU-CUB-1` and DNA alias
   `CUB-DNA-MV1` the same specimen/material? An explicit crosswalk would avoid
   inferring the relationship from similar names.
4. Which collection date is intended: GenBank's 22 March 2023 or the article,
   BioSample and SRA's 23 March 2023? The inspected fields contain dates only,
   so we have not assumed a timezone explanation.
5. Could you clarify the chromosome 7 annotation history, including the changed
   `orf314` protein version/partial context and the genome map's `polB` versus
   deposited `dnaB` label? We have retained these as source annotations without
   assigning functional equivalence.

The orientation issue is resolved for the exact deposited versions. The request
concerns the remaining paper-to-reference and specimen/date mapping.

## Historical clinical sting records

Recipient: custodian of the
[NESP venomous jellyfish database](https://eatlas.org.au/data/uuid/09311b48-e6f1-484f-945b-8a5b5bfba232).

Subject: Historical workbook and de-identified source-to-event crosswalk

We recovered the official October 2017 archive using its historical catalogue
locator. Its README documents Excel-to-CSV conversion; the published CSV has
265 source records. These source IDs match the historical service and are all
contained in the later 1,081-record extract. We also reconciled the CSIRO
occurrence identifiers across three archive versions. Could you clarify:

1. Is the original `eAtlas_extract_event_20171018.xlsx` available, or is there
   an archive/conversion receipt confirming the scope of the published CSV,
   including any omitted sheets, formula results or amendments?
2. Is there an auditable de-identified mapping from source-record IDs to
   adjudicated sting events, including duplicate/merged-report decisions,
   ambiguous links, decision dates and the adjudication rule?
3. If repeated people are relevant and permitted within the existing access
   conditions, is a stable de-identified person key available separately from
   event and source-record keys? Names, contact details and reidentification
   material are not needed.
4. How does the report's 1,268-record public database relate to the 265-record
   historical and 1,081-record expanded extracts? A version/filter crosswalk
   would establish the appropriate denominator.
5. Are there documented corrections explaining the earlier observed changes
   in individual day/clock fields across releases? We have not used those
   fields to infer identities or deduplicate events.

Our accepted mapping concerns source records. Blank event/person fields in the
occurrence archives do not establish independently distinct events or people.
Clinical narratives have not been included in this qualification.
