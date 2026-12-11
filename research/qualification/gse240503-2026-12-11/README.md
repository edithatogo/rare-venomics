# GSE240503: original-source acquisition and qualification

**Scope:** source access, workbook integrity and aggregate assay/participant
metadata only. No response effects, new model, statistical tests or scientific
admission were produced. This source remains separate from the accepted
GSE92866 one-year whole-blood benchmark.

## What is available

The acquired processed workbook is complete: **45,365,446 bytes**, SHA256
`26ed4e564a8530e7dd6de3c7fdd6725f20d8913468693b77eaa5fb3a00605c92`.
The 10-member ZIP passed CRC checking and expands to 154,278,254 bytes. Its
single sheet, `SYSTACT_Th2_RNAseq_preprocessed`, contains **18,763 unique gene
symbol rows and 187 sample columns**. All **3,508,681 measurement cells** are
finite numeric values, with no missing cells, duplicated gene keys or formulas.
Every sample header exactly matches one GEO sample's source description, and
the column order matches GEO record order. The 187 GEO samples also match the
series sample list and carry 187 distinct BioSample and 187 distinct SRA
experiment accessions.[1][2]

The assay is sorted **human CD4 Th2-cell RNA sequencing from PBMCs**, on
**Illumina NextSeq 500 / GPL18573**. The paper and sample protocols describe
single-end 75 bp sequencing and total-RNA library preparation with ribosomal-RNA
depletion. This is not a whole-blood expression matrix.[2][3]

## Participants and time points

The deposited RNA-seq subset represents **38 source-labelled people**: 10 healthy
controls, 14 venom-allergic participants and 14 pollen-allergic participants.
Repeated donor labels in the source titles agree with the donor component of
all 187 raw-file names. No donor/time cell is duplicated. This is source-reported
identity evidence; it does not establish genetic unrelatedness or any linkage
to another study.[2]

| Declared time | Healthy controls | Venom allergy | Pollen allergy |
| --- | ---: | ---: | ---: |
| 0 h | 10 | 14 | 14 |
| 8 h | 10 | 14 | Not in this group's schedule |
| 24 h | 10 | 12 | 14 |
| Day 7 | 10 | 12 | Not in this group's schedule |
| 2 weeks | 10 | Not in this group's schedule | 13 |
| 6 weeks | 10 | Not in this group's schedule | 12 |
| 12 weeks | 10 | Not in this group's schedule | 12 |
| Assays | **70** | **52** | **65** |
| Distinct source-labelled people | **10** | **14** | **14** |

All ten healthy controls have seven visits. Twelve venom-allergic participants
have four visits and two have two visits. Eleven pollen-allergic participants
have five visits, two have four and one has two.[2]

**The filename `T` codes are group-dependent visit indices.** For example, `T1`
means 8 h for the healthy and venom-allergic groups but 24 h for the
pollen-allergic group. A universal conversion from `T1` to elapsed time would
misclassify samples. The qualification record preserves the exact declared
group/time mapping without exporting participant-labelled rows.[2]

The paper's broader multiomics study enrolled **44 people**: 18 venom-allergic,
16 pollen-allergic and ten healthy controls. It states that the first three
venom-allergic participants were not included in RNA-seq because of sorting
issues, that other losses were mainly extraction failures, and that one sample
was excluded because CD127 staining was omitted. These general explanations do
not individually account for every donor or visit absent from the deposited
38-person assay subset. The paper's source-data workbook is a relevant
follow-up locator for this missingness question.[3]

## Measurement interpretation and processing

GEO describes the workbook as normalised read counts. The paper and GSM
protocols describe low-expression filtering, TMM normalisation and voom
transformation before the authors' limma analysis. The workbook itself contains
**1,063,856 negative values**, no exact zeros and no integer-valued measurement
cells; the global numeric range is approximately **-6.673 to 14.117**. These are
source-format checks, not biological response results.[1][2]

The negative continuous values rule out interpreting this workbook as raw
counts. They are compatible with transformed expression. The exact exported
stage and units, as well as voom weights or a complete raw-count matrix, are not
established by the workbook header alone. No additional logarithm, count model
or normalisation is justified from this acquisition record. The paper links
the original analysis code through Zenodo record **13926742**; that code was
not acquired or executed in this bounded check.[3]

## Batch evidence

No explicit sample-level batch field is present in the acquired GSM
characteristics. Raw-file names contain 20 distinct leading tokens: 15 tokens
occur in ten samples, four in nine and one in a single sample. Fifteen tokens
span more than one disease group. They are candidates for sequencing-run or
flowcell provenance, but their interpretation as complete analytical batches
has not been established. Extraction and library preparation batch assignments
are not inferred from them.[2]

The paper describes inspecting PCA coloured by batch, but this is not a
deposited sample-level batch map. Batch structure and exact measurement export
must be qualified for any later question before choosing an estimable analysis.
No rank, model or contrast admission was undertaken here.[3]

## Rights and supplementary-source boundary

The original paper XML explicitly supplies **CC BY 4.0**, with attribution and
third-party credit-line exceptions. The paper and its exact source are cited
below. Public GEO workbook and metadata intake uses the existing project basis
for NCBI public molecular-database redistribution with attribution; no
accession-specific Creative Commons licence is invented for the GEO objects.
The original files remain unchanged.[3]

The paper distinguishes the public RNA-seq deposit from **restricted raw CyTOF
FCS data**, offered through an academic non-commercial request route. No CyTOF
request was made, restricted files were not accessed, and RNA-seq access does
not expand their reuse rights.[3]

The XML supplies these literal supplementary-file locators; they were not
downloaded in this check:

| Supplement | Locator in the paper XML |
| --- | --- |
| Supplementary information | `41467_2024_54684_MOESM1_ESM.pdf` |
| Reporting summary | `41467_2024_54684_MOESM2_ESM.pdf` |
| Transparent peer review | `41467_2024_54684_MOESM3_ESM.pdf` |
| Source data | `41467_2024_54684_MOESM4_ESM.xlsx` |

Direct web opens of the PMC article page and Zenodo code-record page encountered
browser-check/access failures. The acquired, hash-verified XML supplies the
paper content and locators; failed web opens are not presented as source-code
or supplementary-file access.

## Reproducibility and current disposition

`qualification.json` records complete aggregate checks and exact original
identities. `qualify_gse240503.py` is a reproducible source-only parser, reusing
the repository's bounded workbook readers. It streams the full rectangle,
validates original bytes and joins the declared sample names in memory without
writing a participant-labelled derived table. It leaves every original intact.

The source is **acquired and structurally qualified**, while scientific
admission remains **false**. The next source questions concern the exact
transformed export, available weights/counts, missing donor/visit explanations
and explicit batch mapping. These are separate from any later biological
comparison, clinical outcome claim or linkage to GSE92866.

## Exact originals and references

| Original | Bytes | SHA256 |
| --- | ---: | --- |
| Processed workbook | 45,365,446 | `26ed4e564a8530e7dd6de3c7fdd6725f20d8913468693b77eaa5fb3a00605c92` |
| GEO sample metadata | 858,179 | `35e1c7a19d4b0457245aa9e4c75e6ab1b3c005a5c7d286ed0a1e875173201749` |
| Original series metadata | 12,956 | `e6ce2cc45a94928b405493284878493f5cccb1a16595aca928beef34d2f1e6fc` |
| Paper XML | 251,976 | `50f270d0266cd5d4580d3dc6a61496029015e675e2de7112c637909d4fd9af97` |

[1] [Original processed workbook](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE240nnn/GSE240503/suppl/GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx).

[2] [GSE240503](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503),
[full sample metadata](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503&targ=gsm&form=text&view=full),
[PRJNA1003930](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1003930).

[3] Pogorelov and colleagues, Nature Communications 2024,
[DOI 10.1038/s41467-024-54684-2](https://doi.org/10.1038/s41467-024-54684-2),
[exact paper XML](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC11599746/fullTextXML),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The paper identifies [Zenodo code record 13926742](https://zenodo.org/records/13926742)
and a separate restricted CyTOF route; neither was used as an input to an
analysis here.
