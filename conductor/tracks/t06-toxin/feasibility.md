# T06 — source and model feasibility

Assessed **28 November 2026 (Australia/Brisbane)** against repository main
`e3e83d95e46dec61dfae4f5057c1dd65eb33409f`. This is the public-source assessment
specified in [plan Batch A](plan.md#feasibility-first-batches), an N0/dependency
input. It is not a completed scientific N0/N1 review, model run or admission.

The initial assessment below is historical. The latest
[processed-input
qualification](#2-december-continuation--processed-inputs-and-n0)
and [dated N0](n0.md) record subsequently authorised bounded acquisition and a
narrower benchmark decision; no N1 or outcome analysis is completed.

## Decision

**Retain a descriptive complement-pathway consumer; hold quantitative
genotype-by-venom prediction.** The named human and venom sources establish
disease context and component evidence, but no qualified joint genotype,
exposure and response reference. Their combination does not supply an
identifiable model. Missing measurements remain unknown, not zero.

The [source
receipt](../../../research/qualification/model-input-readiness-2026-11-28.json)
records metadata response hashes, actual inventories, retrieval limits and the
separate CpGPT checkpoint-membership assessment. No patient-level table,
molecular payload, model weight or inference output was acquired for this work.
Source-linked Bronze is sufficient; no new runtime, solver, adapter or schema
package is needed. The existing [model
assessment](../../../research/model-selection-2026-11-28.md)
continues to govern conditional AG2 and consequence-specific annotations.

## Human source: distinguish clinical people from expression assays

The [GEO record for
GSE261305](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE261305)
lists **108 biopsy assays** on GPL25507. It describes bulk FFPE kidney RNA using
the 770-gene NanoString PanCancer Immune Profiling Panel, not single-cell UMI
sequencing. Its two expression cohorts are:

1. Expression cohort: Native-biopsy discovery

   C3 glomerulopathy biopsies: 18: 11 C3GN, 7 DDD

   Other glomerular-disease controls: 36

   Assays: 54

2. Expression cohort: Allograft-biopsy testing

   C3 glomerulopathy biopsies: 13 recurrent C3G

   Other glomerular-disease controls: 41

   Assays: 54

The [original clinical study](https://doi.org/10.2215/CJN.0000000000000474)
has a separate **18-person transplant cohort**. Ten of the 13 recurrent-C3G
expression biopsies came from that cohort, with three additional cases. Genetic
testing was available for 12 clinical participants; six had reported variants,
only one interpreted as potentially disease-causing, without an available ACMG
classification. These aggregate counts do not qualify an assay–person–genotype
crosswalk or establish 108 independent, genetically confirmed people.

The actual supplementary listing contains `GSE261305_RCC_files_Final.xlsx`
(576,086 bytes) and `GSE261305_normalized.xls.gz` (650,942 bytes). HEAD requests
confirmed availability and length; neither body was read. The workbook name
does not establish validated raw-count semantics. Matrix, MINiML and SOFT
payloads were listed but not fetched. Source hashes cover the metadata
responses,
not these molecular objects.

The paper conditions clinical-data sharing on appropriate IRB approvals and
separately points to GEO for transcriptomics. Public listing, research-use
permission, redistribution and institutional classification remain separate.
No clinical-data request or institutional determination was made here.

## Venom source: related deposits are not accession aliases

[PRIDE PXD003403](https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD003403)
describes pooled venom from two reported *Ophiophagus hannah* individuals
(taxon 8665), originating from Malaysia and obtained from Kentucky Reptile Zoo.
Brazil is submitter-country metadata. Exact locality, individual contributions
and a modern taxonomic reassignment were not established.

The [original paper](https://doi.org/10.1074/mcp.M115.056523) assigns PXD003403
to **bottom-up** data. Its related [MassIVE deposit
MSV000079351](https://massive.ucsd.edu/ProteoSAFe/dataset.jsp?accession=MSV000079351)
identifies **PXD004160**. Preserve that relationship instead of merging the
accessions. Three raw filenames and declared sizes overlap; payload identity
has not been checked.

| Deposit | Inspected file metadata | Declared bytes | Payloads read |
| --- | --- | ---: | ---: |
| PXD003403 | 3 RAW, 3 SEARCH, 1 OTHER | 2,988,039,396 | 0 |
| MSV000079351 / PXD004160 | 129 raw, 106 peak, 1 result | 39,011,223,423 | 0 |

The paper identifies CVF accession **I2C090 in native analysis of this pooled
material**. This is paper-level evidence, not a claim that the seven PXD003403
objects reproduce the native result. The paper describes relative ion-abundance
and NSAF methods; bulk BCA protein concentration and intact molecular mass do
not supply CVF-specific absolute concentration. A CVF-specific relative fraction
was not verified because molecular supplements were not inspected. Its bottom-up
triplicates are technical measurements of one digestion, not biological
replicates.
No study-specific CVF kinetics or host exposure/response time course was found
in the inspected paper. A cited functional study is not a measurement of this
pool.

## Source-to-parameter map

This is an input-compatibility map, not a fitted parameter table. No numerical
value is imported into a biological model.

1. Needed quantity: Targeted expression

   Species / compartment / unit: Human, bulk kidney biopsy; assay counts or
   normalized expression

   Evidence inspected: GSE261305 design and file metadata

   Disposition: Descriptive pathway context; numeric matrix and participant
   independence unqualified. Not plasma protein concentration.

2. Needed quantity: Exact genotype and functional consequence

   Species / compartment / unit: Human allele/transcript and linked person;
   activity change with defined units

   Evidence inspected: Aggregate clinical genetics only

   Disposition: No eligible allele–assay linkage or quantified functional effect
   established. An AG2/AlphaMissense score cannot supply it.

3. Needed quantity: CVF identity

   Species / compartment / unit: Reported *O. hannah*, pooled venom; protein
   accession

   Evidence inspected: Native result in the original paper

   Disposition: Presence supported at paper level; exact sequence/proteoform and
   activity not qualified as executable inputs.

4. Needed quantity: Active CVF exposure

   Species / compartment / unit: Relevant host compartment; concentration over
   time

   Evidence inspected: Relative proteomic methods and bulk protein measurement

   Disposition: CVF-specific magnitude unverified; absolute concentration,
   exposure and bioavailability not established.

5. Needed quantity: Complement state / response

   Species / compartment / unit: Human plasma or relevant tissue; concentrations
   and time courses, defined terminal endpoint

   Evidence inspected: Published models and external experiments

   Disposition: Source pair contains no matched genotype-by-exposure response.
   Kidney RNA is not C3a/C5a, MAC or haemolysis measurement.

6. Needed quantity: Reaction and regulatory parameters

   Species / compartment / unit: Defined species/compartment; rate/activity
   units

   Evidence inspected: Existing model assumptions and published parameters

   Disposition: No measured transfer from these deposits. Identifiability and
   species/context validity unresolved.

7. Needed quantity: Independent functional validation

   Species / compartment / unit: Separate biological units and study; frozen
   endpoint

   Evidence inspected: No qualified paired reference

   Disposition: Hold N1/model execution; correlated prediction scores are not
   replication.

## Existing models before choosing a solver

1. Reference: [Sagar et al., 2017](https://doi.org/10.1371/journal.pone.0187373)

   Useful scope: Reduced lectin/alternative complement model; 18 ODEs, 28
   parameters; C3a/C5a

   Validation and implementation limits: Fits and held-out conditions come from
   the same experimental study. Authors explicitly report underdetermined
   parameter estimation and imperfect kinetics. Factor B/D assumed non-limiting;
   no MAC. [Original Julia
   repository](https://github.com/varnerlab/Complement_model_repository/tree/0b05998085bb19b3cf5633b5cb169b2e4be4c622)
   is MIT licensed; runtime/reproduction not tested here.

   Decision: Smallest inspectable reference for a later justified
   reproducibility task; no parameter transfer from the candidate sources.

2. Reference: [Bansal et al., 2022](https://doi.org/10.3389/fphar.2022.855743)

   Useful scope: Alternative/terminal pathways in plasma and erythrocyte
   surface; 311 states, 139 kinetic parameters

   Validation and implementation limits: MATLAB/SimBiology. Comparisons include
   human complement and guinea-pig erythrocyte lysis; some rates were adjusted
   to comparison data. Patient variability deferred. Article is CC BY;
   downloadable executable contents/licence not verified.

   Decision: Observable/compartment reference, not a justified present runtime
   or CVF/kidney model.

3. Reference: [Caruso et al.,
   2020](https://doi.org/10.1371/journal.pcbi.1008139)

   Useful scope: Fluid/surface complement, haemolysis and PNH; 226 reactions,
   121 parameters

   Validation and implementation limits: MATLAB/SimBiology, distinct
   estimation/verification evidence with remaining mismatches. Local sensitivity
   is not proof of identifiability. Article CC BY; indexed [BioModels
   record](https://www.ebi.ac.uk/biomodels/MODEL2206230002) and executable
   licence/content were not successfully retrieved.

   Decision: Revisit only for an actual haemolysis consumer. Do not mislabel
   reaction count as ODE count.

[Hew et al., 2020](https://pubmed.ncbi.nlm.nih.gov/32526239/) describe CVF's
distinct convertase behaviour; normal-complement parameters cannot simply be
relabeled as CVF parameters. [Morser et al.,
2018](https://doi.org/10.1111/jth.13964)
report context-dependent effects of CPN/CPB2 deficiency in mice across CVF and
HUS models. That is independent mechanistic evidence, not validation of human
rare alleles, this venom pool or envenomation severity. No experimental protocol
or toxin-response optimisation is introduced here.

## Receiving scope and next decision

The source/metadata assessment is [received and
archived](../../archive/model_input_readiness_20261128/index.md)
after independent content/artifact review, exact-current-base
native-hook/strict,
privacy, dependency/provider checks and passing receiving-main verification.
The original scientific tasks and parent T06 remain open.

Proceed with an annotated evidence map only if it serves a named question.
Quantitative work needs a linked eligible genotype and measured functional
change, defined exposure, relevant response measurements, an independent
validation reference and source-specific rights. Freeze the actual estimand,
units, conventional comparator, uncertainty and rejection rules at N1 before
execution. A source search is not evidence that no suitable dataset exists
elsewhere; this hold applies to the inspected pair and proposed consumer.

This is research planning, with no clinical susceptibility or treatment claim,
new wet-lab work or journal submission. It does not complete the institutional
or official-device requirements, delay T02/V01, or take ownership of T01/T07's
active source and backend branches. Source verification and suitable existing
methods are reused; a solver, port or model API is deferred until a real
quantitative consumer warrants it.

## 2 December continuation — three priority source manifests

The [CellGemma plan](../../../research/cellgemma-t06-plan-2026-12-02.md) is
received
through [PR #78](https://github.com/edithatogo/rare-venomics/pull/78), with its
[planning acceptance archived](../../archive/cellgemma_plan_20261202/index.md).
The owner then authorised the remaining work. This continuation completes the
bounded metadata source-decision batch on base
`e2e63531c89cbf5c7344703c12ea8cee85401f3b`. Its
[aggregate
receipt](../../../research/qualification/t06-source-readiness-2026-12-02.json)
records actual API/document response hashes, failed routes, independent metadata
checks and the remaining consumer-specific requirements. No molecular payload,
patient-level table, model weight or inference output was acquired.

### What changed from the initial plan

1. Source: **PXD041548**

   Actual metadata now verified: PRIDE project, complete 61-file API inventory
   and matching public directory: 60 RAW and one SEARCH object, **52,750,107,582
   declared bytes**. The project explicitly declares **CC0**. The linked
   checksum manifest covers all 61 file basenames.

   Decision and next missing input: Retain a narrower observed urinary
   host-injury candidate at V01. The authoritative
   person/specimen/group/technical-repeat crosswalk is not supplied by the
   inspected inventory; original T06 and CellGemma use stay held.

2. Source: **GSE126575 / PRJNA522424 / SRP185906**

   Actual metadata now verified: GEO and SRA independently connect **192
   assay/BioSample/experiment/run records** and 192 individual count filenames.
   The observed deposit has 150 venom-labelled assays, 24 water controls and 18
   untreated controls, with two assays in each of 75 treatment/time strata.

   Decision and next missing input: Strongest metadata identity mapping of these
   RNA leads. Actual count semantics, biological repeat structure,
   source-description discrepancies, independent reference and a supported model
   task remain unqualified. A processed-count consumer need not wait for an
   unrelated raw-read workflow.

3. Source: **PRJNA855360 / SRP384752**

   Actual metadata now verified: Public project XML and **25 bulk RNA
   experiments/runs**, all linked to the same BioSample. Twenty libraries have
   four condition series across five time labels; the other five have
   control/intervention labels.

   Decision and next missing input: A small tissue-response case-study lead. The
   two donors described in the paper cannot be assigned to the deposited RNA
   libraries from these records. An existing
   donor/biopsy/library/control/endpoint crosswalk is the next missing input.

Primary metadata: [PRIDE
project](https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD041548)
and [files](https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD041548/files);
[VenomSeq GEO
series](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575&targ=self&form=text&view=brief),
[assays](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575&targ=gsm&form=text&view=brief)
and [SRA
RunInfo](https://trace.ncbi.nlm.nih.gov/Traces/sra-db-be/runinfo?acc=SRP185906);
[skin project](https://www.ebi.ac.uk/ena/browser/api/xml/PRJNA855360) and
[skin SRA
RunInfo](https://trace.ncbi.nlm.nih.gov/Traces/sra-db-be/runinfo?acc=SRP384752).
These are mutable source records; the receipt identifies the exact observed
responses. Response hashes do not make the upstream record immutable or verify
any untransferred molecular file.

### PXD041548: affirmative licence and inventory, unresolved linkage

The project and [original article](https://doi.org/10.1371/journal.pntd.0012072)
describe 10 AKI, 10 non-AKI and 10 healthy-control participants with two
technical
replicates per sample. The paper supplies the stage-2 selection and clinical
sampling/outcome context. Sixty RAW files agree with the aggregate arithmetic;
they do not independently establish those group assignments or the mapping to
people. No standalone sample dictionary or SDRF is listed. Whether a useful
crosswalk is embedded in the uninspected search output or protein-result
workbooks remains unknown. Full raw reprocessing also needs its exact reference
database and parameter inputs, which this listing does not qualify.

The API's checksum fields are empty, but the linked
[checksum.txt](https://ftp.pride.ebi.ac.uk/pride/data/archive/2024/03/PXD041548/checksum.txt)
contains 61 entries. Its source names contain Windows directory prefixes.
`PureWindowsPath.name`, independently checked by replacing backslashes and
selecting the final path component, gives 61 unique basenames matching the API
without collisions. No original paths or individual filenames are exported.
The 40-character hexadecimal digests are compatible with SHA-1, but the file
does not declare the algorithm. Coverage of a declared checksum list is not
payload-integrity verification.

PRIDE's own **CC0 declaration** is affirmative source-licence evidence, separate
from the article's CC BY licence. Selected reference assets, scientific use,
institutional classification and any future derivative release retain their
own requirements; no blanket new author permission is inferred. The deposit is
urinary proteomics, with no verified genotype or RNA input.

### VenomSeq: complete metadata identity, two design discrepancies

All 192 assay records map to BioSample and SRA experiment identifiers, and each
experiment maps to one run. The GEO filelist names 192 compressed count files
inside a 22,108,160-byte TAR; the members' declared sizes sum to 21,954,697
bytes.
A separate count-matrix object's HEAD response declares 3,039,015 bytes. Neither
object body was read. Do not add TAR-member sizes to the TAR's transfer size or
treat the archive name `RAW.tar` as evidence that its contents are raw reads.

The deposit describes one IMR-32 cell context, two plate prefixes with 96 assays
each, and 25 numeric venom-material labels. These are not 192 independent
people,
genotypes or animal specimens. The article's taxon table includes a genus-only
identification; retain material labels instead of asserting 25 fully resolved
species. The broader paper's other experiments are not thereby part of this
192-assay deposit.

Preserve two differences from [the original
paper](https://doi.org/10.3390/toxins15070451):

- GEO/ENA and the actual assay grouping support two assays per treatment/time,
  24 water controls and 18 untreated controls; the paper's Table 2 and section
  4.5 describe three replicates, 12 water controls and nine untreated controls.
  Do not infer a missing-assay total or silently correct either source.
- All 192 archived runs declare `SINGLE`, with no spots with mates. The paper
  describes demultiplexed paired-end reads. How the deposited representation
  relates to the original sequencing/barcode arrangement remains unqualified.

The extended ENA file report timed out and its project-linked minimal FASTQ
report returned HTTP 500. The distinct SRA RunInfo route succeeded. SRA
`size_MB` values sum to 14,667 provider units; this is not an exact byte count.
`RunHash`/`ReadHash` are populated metadata fields, not qualified FASTQ
checksums.
Failed ENA retrieval does not mean raw files are absent. Raw-file manifest
recovery is needed only if raw reprocessing is actually selected; a count-based
consumer instead needs its selected count bytes, gene/column identity, QC,
normalisation and control semantics qualified.

The paper and ENA/INSDC policy affirm public scientific reuse. The GEO
disclaimer
request returned a challenge page despite HTTP 200 and is not recorded as a
successful policy retrieval. Keep the source/owner terms separate from the
article licence and from institutional or model-use admission. No supported
whole-venom input representation or checkpoint independence is established.

### Skin RNA: deposited runs do not resolve donor dependence

The [skin study](https://doi.org/10.3390/toxins16060276) reports two skin
donors.
The 25 archive runs all have one shared BioSample, an identical generic sample
name and empty subject identifiers. Neither pooling nor donor allocation follows
from that shared identifier. The control/intervention library labels do not
encode their times, and RunInfo provides no RNA-to-histology/protein crosswalk.
The qualified independent-donor count for these RNA observations therefore
remains **unknown**, not two or 25.

All 25 runs declare paired-end bulk RNA on HiSeq 2500. Their 25 run-object URLs
were not opened; those references are not a FASTQ file count. Rounded `size_MB`
values sum to 100,337 provider units. Exact FASTQ/submitted-file bytes and
checksum
coverage remain unknown after the bounded ENA failure. NCBI policy supplies an
affirmative public reuse basis without transferring contributor rights; the
article licence and `Consent=public` field do not determine a secondary
protocol's
institutional classification or admit a particular model-training/release use.

### Completed checks and precise next decision

An independent Python 3.15.2 metadata check recomputed **20 response/header
lengths and SHA-256 hashes**, the 61-file inventory/checksum basename join, the
192-assay accession/count-filename joins and the 25-run shared-BioSample result.
The first reviewer checksum comparison failed because it compared full Windows
paths with API basenames; after explicit collision-checked basename extraction,
the declared comparison passed. No source bytes or scientific claim were changed
to obtain that result. The receipt preserves challenge/error/timeout outcomes
and separates header hashes from molecular-body hashes.

This batch resolves public record availability, several inventory/rights facts
and the next missing inputs. It does **not** complete T06.01/.02's scientific
qualification or supply the genotype, active-exposure, kinetic or independent
functional observations required by .03/.04. Keep those holds and the
conditional
CellGemma runtime/quantisation decisions. V01 owns any resulting clinical
host-injury N0/N1 and analysis; an expression benchmark needs its own compatible
input and independent reference. No new owner, adapter, workflow, model runtime,
patient upload, author contact or scientific milestone is introduced.

## 2 December continuation — processed inputs and N0

After the metadata batch was [received through
PR #79](../../archive/t06_source_readiness_20261202/index.md),
the owner explicitly authorised the recommended bounded processed-input and
supplement inspection. This continuation on base
`bc1ba19010e43d780f72f0b65bc62174b2327f8d` records actual molecular acquisitions
and administrative structural qualification. Its [aggregate input
receipt](../../../research/qualification/t06-input-readiness-2026-12-02.json)
contains exact bytes/hashes, retrieval times, source selectors, tools,
diagnostics
and independent checks. Raw matrices, assay rows, peptide rows and source
machine
paths are excluded from this public projection.

1. Source: VenomSeq processed counts

   Observed input evidence: Gzip **3,039,015 bytes**, full CRC/UTF-8 pass;
   **25,132 × 192** rectangular nonnegative-integer matrix. All 192 columns join
   uniquely to GEO after explicit well-number zero-padding normalization. Author
   map resolves **25,000/25,040** numeric IDs; 40 unresolved and 92 ERCC
   separate.

   Current consumer and limit: Structure and recorded assay linkage qualified.
   Provisionally select conventional within-deposit reproducibility/robustness
   at [N0](n0.md). Biological repeat semantics, control/QC/design and N1 remain;
   no raw-read requirement for this consumer.

2. Source: PXD041548 published workbooks

   Observed input evidence: Two official PLOS workbooks; S001 has **2,168**
   identification loci. S002's three Total sheets contain **740/616/532** loci
   with identical 30-column order; coherent union **863 × 30**, with **11,733**
   positive numeric strings and **14,157** empty strings.

   Current consumer and limit: Limited published-result audit feasible. Keep
   blanks missing. The **863 represented / 1,190 paper-reported quantified /
   2,168 identified** scopes remain unexplained; do not claim a recovered
   complete quantified matrix. V01 owns any clinical analysis.

3. Source: PXD041548 selected SEARCH

   Observed input evidence: One complete **21,493,014-byte** Comet text object,
   **134,023** PSM rows with 20 fields. Computed SHA-1 equals its unique named
   provider entry. No additional sample/group/repeat dictionary.

   Current consumer and limit: Only this acquired SEARCH object's integrity is
   verified; 60 RAW files remain unchecked. One RAW stem is linked, but
   study-wide person/technical-pair mapping and exact reference bytes are
   absent. It does not resolve the workbook scope.

4. Source: Skin supplement

   Observed input evidence: Official ZIP contains one seven-page PDF. Figure
   S1's text and image describe histology/RNA biopsy allocation and
   culture-medium endpoints.

   Current consumer and limit: Design-level linkage only; no
   donor/biopsy/library/run/endpoint crosswalk. Hold donor-aware or
   linked-endpoint inference; no RNA payload acquired.

Proteomics group-code interpretation is **inferred from the author's labelled
Venn-sheet membership**, with ten columns per group prefix. It is not an
independently supplied person dictionary. New contrasts need selection,
missingness
and aggregation semantics; a RAW crosswalk is necessary for raw reprocessing or
claims depending on it, not every audit of the existing result subset.

### CellGemma consumer decision

Pinned release `6212145e0131d3744171739ea5232afc6aaa7c76` describes residual
perturbation-response prediction using ranked source genes and a baseline-prior
regime, with assay-specific numeric reconstruction. Its **13 released decoders
include L1000 but no PLATE-Seq**. L1000 calibration does not qualify bulk
RNA-seq
count decoding; the inspected release also does not establish a whole-venom
mixture representation. Profile-only cell annotation appears in pretraining,
without a qualified released task for this known IMR-32 bulk context.
**Skip prediction, adaptation and quantisation for this consumer.**

The complete added-token array was parsed from a **6,291,456-byte HTTP 206
prefix**
of the tokenizer; the full tokenizer was not transferred or executed. It yields
**19,881** native gene strings, including 160 with lower reused token IDs.
Historical author symbols match **18,318** literally and **18,537** after only
required uppercasing: **74.148% of 25,000 mapped symbols**, or **93.2398% of the
native vocabulary**, with no case collisions. This is identifier coverage,
not current annotation validation, expression coverage or model performance.

The [prior-use
receipt](../../../research/literature/2026-12-02-t06-prior-use.json)
records a shared **GSE92742** resource between CellGemma LINCS training and
original VenomSeq CMap/drug comparisons. It does not prove VenomSeq assays
entered
training, but prevents calling reference-derived labels independent validation
without record/split exclusions. It also retains a published GSE126575 reuse
claim with unresolved clinical-sample wording; no clinical validation is
inferred.

### Verification and next action

Python 3.15.2 independently rederived count/column/map/vocabulary results,
workbook union/cells through OOXML, selected SEARCH schema and named provider
checksum equality, skin ZIP membership and **18** retained object/metadata
size/SHA-256 comparisons. Initial CRLF-title and provider checksum-layout parser
assumptions failed and were corrected to observed formats; source bytes and
scientific criteria were unchanged. Source reviewers separately used the
recorded
existing Python 3.12.16 workbook/PDF/model-document tools. No dependency was
added.

The [N0 decision](n0.md) is narrow / benchmark-only. Prepare a conventional
protocol with exact control/plate/time, feature/QC, method,
agreement/uncertainty
and applicable execution rules at N1. Original T06 genotype/mechanistic
requirements
remain held. Public-source reuse evidence supports this inspection;
institutional
status and actual-device acceptance remain separate, without a blanket new
author-permission requirement. No scientific comparison, model run, new
workflow,
paid compute, author contact or parent milestone was completed.
