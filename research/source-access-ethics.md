# Public-data accessibility, terms and ethics triage

## 11 December 2026 selected public-source preservation

The owner explicitly requested acquisition of additional V01, V02 and T06
sources, independent streams with qualified joint work, and preservation on
Hugging Face. This extends the selected source-preservation scope; the existing
current-use institutional determination remains received. It does not assert
a new institutional decision, unrestricted patient-data publication or scientific
admission. Existing private rare-disease and eAtlas source boundaries remain.

The [source-expansion package](qualification/venomics-source-expansion-2026-12-11/README.md)
records the selected original bytes, licences, attribution and independent
review. The corrected, author-published North-West China v2.0 dataset
(DOI 10.5281/zenodo.24753265) has an exact source-specific privacy review and an
independent replay: 116 study pseudonyms, source-shifted dates, broad geography,
no direct identifier fields or private date-offset keys, and no free-form EHR
narratives in the selected clinical tables. Workbook structure and source
checksums were inspected. These findings support preservation of these exact
already public, de-identified originals under CC BY 4.0; they are not a claim of
irreversible anonymity, verified clinical outcomes or permission for new linkage.
LOINC content retains its separate terms, names and required notice in both the
dataset card and an accompanying short licence file.

The AVIP release contains published aggregate tables in original CC BY 4.0 JATS
and its official metadata, with independent equivalence to the six publisher
table files. It does not include NHMD microdata. Selected animal and host-response
originals retain their accession-specific public-source/rights evidence and
biological-unit limits. Preserve source scripts as inert original artifacts;
do not execute them. No author/custodian communication, new experimental
perturbation, clinical deployment or inferential analysis is part of this batch.

## Earlier determinations and source review

Current institutional status: **owner-confirmed determination for current use, 8
December 2026**. The confirmation below supersedes earlier missing-determination
and draft-routing statements for that scope.

Historical source-review baseline: **22 November 2026 public-source and bounded
rights qualification**. Source pages below list public material. The [dataset
rights assessment](dataset-rights.md) and [per-accession JSON
register](registries/dataset-rights.json) record positive reuse/distribution
evidence, article licences, published ethics statements and remaining facts for
the seeds and technical/cell-model leads. File retrieval and integrity checks
are recorded separately in the [initial source
receipt](qualification/initial-source-receipt.md) and [structured
receipt](qualification/initial-source-receipt.json); a listing does not prove a
transfer, and a selected-file check does not verify an entire archive. That
source review itself established neither an institutional determination nor a
public patient-data upload.

## 8 December — owner confirmation for current use

The owner stated: “There is an institutional determination. Continue with the
current use.”
Record this as the institutional basis and authorisation to continue the
existing
current use in T01 and V01. Lack of an institutional determination is no longer
a blocker for that scope; no further confirmation, document copy or reference
number is required to continue it.

The evidence recorded here is the owner's direct confirmation. No institutional
document was inspected, and no institution, decision reference, classification
wording or additional conditions are invented. The earlier 22/25 November and
5 December routing and draft-packet records below remain historical preparation,
not outstanding permission requests for current use.

Source-specific access and redistribution terms, exact file identity, scientific
eligibility, biological/event units, QC, post-QC estimability and N0/N1 remain
separate. This confirmation does not itself admit a cohort or freeze a protocol.
New or unselected datasets, changed uses, clinical deployment and new disclosure
or processing arrangements are not automatically added to the current scope.

## Six separate questions

1. **Repository access:** Is the source publicly released and linked for
   download without an account, access committee or application?
2. **Download verification:** Has the specific file actually been fetched and
   its hash/format checked? Record the file, bytes checked, result and
   limitations in the intake receipt. Keep untested files unverified.
3. **Source research reuse:** What affirmative repository policy,
   source-specific terms and published consent/release evidence support the
   intended analysis? Public GEO release provides positive support. No contrary
   notice was identified for the proposed secondary research within the reviewed
   scope; uninspected file notices remain unknown.
4. **Source redistribution:** Do the applicable terms support distributing the
   exact original or derivative? GEO itself imposes no use/distribution
   restriction, but source-owner claims and any actual file-specific conditions
   remain relevant. An article licence is a separate field, not an inferred
   licence for every repository input.
5. **Institutional research admission:** The owner has confirmed an
   institutional determination for current use, as recorded above. Continue that
   scope without treating the earlier missing determination as a blocker. Public
   GEO status itself is not an institutional decision; materially changed uses
   retain their applicable institutional scope assessment.
6. **Artifact and hosting admission:** May the specific raw file, Silver matrix,
   aggregate result or model be released to Hugging Face under its source terms,
   disclosure assessment and applicable institutional hosting conditions? Decide
   this per artifact. Private visibility, Parquet conversion and aggregation do
   not create rights.

NCBI states that anybody can access public GEO without login and that files can
be downloaded and reused. Its FAQ requires submitters, including non-NIH
submitters, to have appropriate permission for fully public release. NCBI
imposes no restriction itself on GEO data use/distribution **but cannot waive
source submitters' intellectual-property claims**. Sources:
<https://www.ncbi.nlm.nih.gov/geo/info/faq.html> ;
<https://www.ncbi.nlm.nih.gov/geo/info/download.html> ;
<https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html> . These are affirmative
source-use/release evidence, not a review of each original participant consent
form. Do not require unpublished consent forms or new author permission by
default for publicly deposited data.

For Hugging Face hosting, source-specific ontology licences and existing account
assets, use [resources, hosting and reuse](resources-hosting-reuse.md). The
[rights assessment](dataset-rights.md) separates source research use,
distribution and raw/Silver/Gold hosting dispositions. The initial
GSE97362/GSE116300/GSE218186 source review found no notice prohibiting bounded
local IDAT integrity/header checks. Those authorised administrative checks do
not confer scientific-analysis or public-upload approval. No dataset has been
uploaded or mirrored by this review.

## Accession register: public source listings, **no application for GEO-listed files**

1. Accession:
   [GSE97362](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: 450K IDAT raw TAR 2.0 GB; series matrix

   Limitation / qualified use: 235 assay records include CHARGE, Kabuki, and
   controls; KMT2D subset and sample overlap unverified

2. Accession:
   [GSE116300](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: IDAT raw TAR 539.1 MB; beta and M matrices

   Limitation / qualified use: Kabuki *phenotype* cohort, not all KMT2D
   molecular diagnoses; original design describes synthetic controls and other
   relatives

3. Accession:
   [GSE218186](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: EPIC IDAT raw TAR 1.0 GB; processed beta data

   Limitation / qualified use: 62 records including seven affected individuals;
   assess overlap and molecular eligibility. The article declares IC1 raw data
   public here; IC2 raw data are not among its declared public deposits. The
   main article does not establish the reason for IC2 nonrelease

4. Accession:
   [GSE74432](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE74432)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: 450K IDAT raw TAR 1.1 GB

   Limitation / qualified use: 122 records include controls, NSD1 variants and
   Weaver; not 122 independent patients

5. Accession:
   [GSE191276](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191276)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: EPIC IDAT raw TAR 99 MB; signal-intensity
   matrix

   Limitation / qualified use: 3 Sotos, 3 individual controls, **one pooled
   parental DNA sample** (not an independent individual)

6. Accession:
   [GSE191274](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: RNA-seq raw-count matrix 4 MB; raw reads
   referenced in SRA

   Limitation / qualified use: RNA and methylation share some labels; reconcile
   exact matched participants; SRA runs not independently fetched

7. Accession:
   [GSE128801](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE128801)

   Repository-listed public access: **Yes; direct metadata/listing checked**

   Concrete downloadable evidence: [IDAT archive 282.1 MB; beta 27.3 MB;
   intensities 29.7
   MB](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE128nnn/GSE128801/suppl/)

   Limitation / qualified use: 12 blood 450K pedigree records; related TBRS
   cases, mosaic father and relatives. Not 12 independent affected people or the
   broader paper's additional 15 EPIC TBRS cases. Archive transfer not performed
   in this added qualification

8. Accession:
   [GSE120428](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE120428)

   Repository-listed public access: **Yes; direct metadata/listing checked**

   Concrete downloadable evidence: [EPIC IDAT archive 342.5
   MB](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE120nnn/GSE120428/suppl/);
   sample processed tables

   Limitation / qualified use: 13 mixed blood/fibroblast assays, repeated
   patient samples, HESJAS, DNMT3A-overgrowth/PCNT comparators and controls.
   Companion human sequence modalities are controlled EGA data, excluded from
   this public-array assessment

9. Accession:
   [GSE167230](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE167230)

   Repository-listed public access: **Yes**

   Concrete downloadable evidence: Mixed 450K/EPIC IDAT raw TAR 270.6 MB; beta
   matrix 13.7 MB

   Limitation / qualified use: **Only seven deposited samples**: ICF1 (1), ICFX
   (2), SETD2 Sotos-like (2), TBRS (2). Earlier comparison study also reused
   other cohorts; no independent controls in this accession

10. Accession:
    [GSE66552](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE66552)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: 450K IDAT raw TAR 548.8 MB

    Limitation / qualified use: 45 samples: Williams deletion, reciprocal
    duplication and controls; dosage comparison is already published

11. Accession:
    [GSE125367](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE125367)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: EPIC IDAT raw TAR 778.2 MB; signal-intensity
    matrix

    Limitation / qualified use: SMARCA2 affected, controls and uncertain
    variant-test cases must be separated

12. Accession:
    [GSE152427](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152427)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: Public raw TAR 161.2 MB, signal intensities
    232.9 MB

    Limitation / qualified use: GEO lists raw TAR, but IDAT contents of archive
    not checked; 57 assay records and control/relative composition require
    review

13. Accession:
    [GSE152421](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152421)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: RNA-seq raw-count table 1.8 MB, processed
    table 3.5 MB; SRA raw reads referenced

    Limitation / qualified use: 36 RNA assay records, not 36 affected persons;
    raw SRA run permissions / pairing not separately checked

14. Accession:
    [GSE221644](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE221644)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: EPIC IDAT raw TAR 399.5 MB; processed matrix
    116.3 MB

    Limitation / qualified use: 17 PBMC samples; AGS RNASEH2B genotype-specific
    context. Published ethics text not retrieved in the bounded rights audit;
    minimise rare genotype/phenotype/family linkage in proposed public
    derivatives

15. Accession:
    [GSE269416](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE269416)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: EPIC IDAT raw TAR 4.2 GB; normalised beta
    matrix 1.8 GB

    Limitation / qualified use: **290 public records**, whereas the publication
    discusses a larger cohort (582). Includes replicates and a few
    saliva/fibroblast specimens; not a pure CHD2 cohort

16. Accession:
    [GSE261305](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE261305)

    Repository-listed public access: **Yes**

    Concrete downloadable evidence: Open GEO xlsx/normalised text (~0.6 MB each)

    Limitation / qualified use: **Targeted 770-gene NanoString kidney
    expression**, not a whole-transcriptome assay or confirmed inherited
    complement-genotype cohort

17. Accession:
    [PXD003403](https://proteomecentral.proteomexchange.org/cgi/GetDataset?ID=PXD003403-1)

    Repository-listed public access: **Released public ProteomeXchange record**

    Concrete downloadable evidence: PRIDE FTP dataset location explicitly
    listed; file transfer untested

    Limitation / qualified use: King cobra **venom composition**, not human
    host-response proteomics; legacy FTP access requires further download check;
    dataset- and file-specific rights not cleared

18. Accession:
    [GSE301386](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE301386)

    Repository-listed public access: **Yes; direct series and all 15 sample
    metadata checked**

    Concrete downloadable evidence: [1.0G listed GEO
    archive](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE301nnn/GSE301386/suppl/);
    sample bigWig tracks and SRA links

    Limitation / qualified use: Wild-type H1 hESC CUT&RUN: five targets
    including IgG, three labelled replicates each. Reference chromatin, not a
    patient/mutant-rescue cohort. No archive or sequencing files transferred;
    RAW.tar name does not establish FASTQ contents

**Public access** here means the *repository landing page lists public
downloadable material*. It does not mean successful local file transfer, rights
clearance, cohort independence, participant-level phenotyping, or unrestricted
redistribution. Source pages were checked 22 November 2026; GEO records may
change.

The [per-accession rights register](registries/dataset-rights.json) also covers
paired technical GSE86829/GSE86831/GSE86833 and GSE92580/GSE92577/GSE92579, plus
GSE289159/GSE289158 and GSE299394/GSE309381 discovery leads. Parent/subseries
entries are provenance records, not extra independent studies. The latter leads
retain their explicit direct-file verification limits.

The **28-record** register includes the newly source-qualified Wheeler-linked
GSE128801/GSE120428/GSE301386 leads. Their official metadata/file listings
support source research use and distribution, with exact-file and hosting
qualifications retained; none has had a full assay archive downloaded in this
added review. Consider their actual relatedness, tissues, modalities and
existing prior use before prioritising additional diseases, instead of relying
on GSE167230 alone. GSE120428's public arrays do not release the source paper's
controlled human EGA sequencing.

### What the article licence does and does not establish

GSE97362's [source article](https://pubmed.ncbi.nlm.nih.gov/28475860/) is CC
BY-NC-ND 4.0; the Sotos GSE191274/GSE191276
[article](https://pubmed.ncbi.nlm.nih.gov/35094088/) is CC BY-NC 4.0. These
notices do not automatically restrict independent analysis of separate publicly
deposited GEO numerical files, nor do CC BY articles automatically license every
external input. GSE125367 and the two technical benchmark articles have explicit
data-waiver language with stated scope/exceptions. Retain article and dataset
rights separately, including for copied figures or supplements. PXD003403 is a
2016 legacy PRIDE record: do not assign it CC0 solely from the prospective
post-2020 policy described by
[PRIDE](https://academic.oup.com/nar/article/50/D1/D543/6415112).

## Human research ethics and reuse in Australia

The [NHMRC National Statement
(2025)](https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research)
is effective from **23 June 2026**, confirmed on the official page during this
review. Section 3.1 addresses secondary use of information, scope of consent,
reasonable participant expectations, privacy and identifiability. Exemption is
an **institutional or appropriate review-body determination**, not a declaration
the dataset downloader can make. This is particularly important for small,
rare-disease molecular cohorts with variant/phenotype metadata and
reidentification risk. NHMRC's current page describes review of selected
provisions on the definition of human research and exemption criteria; check the
final operative guidance and [consultation
notices](https://consultations.nhmrc.gov.au/) before the research protocol is
lodged.

Queensland Health [research ethics and governance HSD
QH-HSD-035](https://www.health.qld.gov.au/system-governance/policies-standards/health-service-directives/research%2C-ethics-and-governance)
applies when an HHS collaborates or research is undertaken at an HHS. [Metro
North's guidance](https://metronorth.health.qld.gov.au/research/ethics/exempt)
includes public-domain data as an example potentially eligible for exemption and
describes **submitting for formal exemption determination**. A
CHHHS/HHS-affiliated project should document its institutional review pathway
and governance even when source data are entirely public. Do **not** infer that
reuse of existing GEO matrices requires a fresh HREC application in every
circumstance either: request the appropriate exemption/low-risk/HREC
determination based on the actual protocol and material.

If future work uses Queensland Health clinical records, consented local
biospecimens, identifiable data, linked case information or controlled-access
datasets, reassess research ethics and site authorisation separately. Existing
public-data status does not carry over to new clinical source material. Avoid
public Git commits of patient-level matrices, combinations of rare variant +
age + phenotype, or participant-linked redistributable datasets until permission
and privacy decisions are documented.

### Suggested institutional determination packet (not a submitted application)

A protocol limited to public open-access, previously deposited data; source
accession and sponsor/publication; anticipated reuse purpose; exactly which
files and metadata are needed; whether personal information is present or
reasonably re-identifiable; consent/use-notice audit; download/storage/retention
plan; public output disclosure limits; source terms; intended collaborator
institutions; and a request for **written determination** of ethics review
requirements and any relevant HHS governance pathway.

## Ontology and software licensing are separate

- **MONDO:** open CC BY 4.0; cite and pin release:
  <https://mondo.monarchinitiative.org/pages/download/> .
- **HPO:** freely usable, subject to the HPO project's actual licence
  requirements for acknowledgement, version and integrity of source ontology
  files: <https://human-phenotype-ontology.github.io/license.html> . Do not
  assume
  HPO itself is CC0 or that modifications may be redistributed as an official
  HPO release.
- **OMIM:** research usage is encouraged; identifiers and certain tables are
  accessible openly, but bulk gene–phenotype downloads may require registration
  and public redistribution/integration may require licensing. Avoid copying
  OMIM proprietary prose into the repository:
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC6323937/> .
- **GEO** and **ProteomeXchange:** public file availability is not a blanket
  copyright, consent, privacy or commercial use determination; record conditions
  at each accession.

## Independent admission records for T01

A dataset can be **discovered_public** on repository evidence and
**source_reuse_supported** / **source_redistribution_supported** on the
documented source policies and notices. These findings need not await a private
consent form or an institutional determination. A finding that no contrary
notice was identified is bounded by the inspected sources and files; it is not a
universal warranty.

Record **download_verified** only for an actually retrieved file with hash and
format checks, including the scope of any header-only check. Record
**research_reuse_eligible** after the intended protocol's source conditions and
applicable institutional basis are recorded; the owner confirmation above
supplies that institutional basis for current use. Record **model_eligible**
only after diagnosis, controls, participant/specimen independence and QC are
established. Record **artifact_release_eligible** separately for each proposed
public object and destination, preserving notices and any qualifications.

Continue the authorised current source review and administrative integrity work
under the recorded owner confirmation. Missing source or scientific facts remain
*unknown*, not approved and not automatically prohibited. Carry concrete
unresolved facts forward with their affected action; do not make every stage
wait for a blanket “all rights cleared” label.

## 22 November — institutional routing review (historical)

The [Flinders application
guidance](https://staff.flinders.edu.au/research/integrity/human-ethics/apply)
and [ResearchNow forms page](https://researchnow-ethics-forms.flinders.edu.au/)
were rechecked on 22 November 2026. They provide an **HREC Exempt Form** for
determining whether a project can be exempt and, where applicable, receiving an
exemption letter. This is a reason to resolve the project's applicable
institutional route once, not to impose a new full HREC review or author-consent
request on each public accession. No application or external communication has
been sent.

The [2025 National
Statement](https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research)
is effective from 23 June 2026. The November–December 2026 consultation
proposals are not yet operative rules. Source permissions, the bounded mirror of
already-public objects, and later scientific human-data analysis remain distinct
records.

## 25 November — P1 written-determination packet (draft; not submitted)

The operative [NHMRC National Statement
2025](https://www.nhmrc.gov.au/research-policy/ethics/national-statement-ethical-conduct-human-research),
effective 23 June 2026, clauses 5.1.15–5.1.18, requires a documented
institutional decision for exemption. Clause 5.1.17(a) is the candidate route
for lower-risk research on data with identifiers removed before researcher
receipt, explicit non-reidentification agreement, safeguards against
unauthorized access/reidentification and sharing that does not add
reidentification risk. Generic public GEO deposit is not automatically
publication under the legal/regulatory mechanism in 5.1.17(d).
Personal-information research without consent needing a waiver cannot be exempt
under 5.1.16. Apply the operative text, not the November consultation proposals.
Rare-disease molecular and paediatric phenotype combinations may remain
reasonably identifiable. The [Flinders application
guidance](https://staff.flinders.edu.au/research/integrity/human-ethics/apply)
provides the HREC Exempt Form and the appropriate review alternatives; ask about
the applicability of the [children/data-access
requirements](https://staff.flinders.edu.au/research/integrity/human-ethics/resources).
If HHS involvement is proposed, separately confirm the applicable Queensland
Health research governance requirements rather than presuming university review
covers that site.

**Project:** Reproducibility and cross-cohort transportability of blood DNA
methylation effects in molecularly defined KMT2D-associated Kabuki syndrome.
Retrospective secondary use of previously deposited public research data only.
No participant recruitment, intervention, contact, new clinical record access,
or individual clinical return of results. Investigators, accountable
institution, approved sites, storage service, retention schedule and decision
reference are for the authorized investigator/institution to confirm.

**Scope and sources:** Proposed first contrast is the native GSE97362 11+11
source-defined subset; GSE116300 and GSE218186 are conditional, separately
qualified replication sources (published 9+9 and IC1 7+55, not yet admitted).
Minimum inputs: raw paired IDAT arrays, source-assigned study labels, molecular
classification needed for eligibility, necessary age/sex/chip and source QC
metadata. No new linkage to clinical or identifying databases; reconcile source
labels only within the permitted research scope. No contact with data subjects.
Explain the potential for genomic/rare-phenotype reidentification even when
direct identifiers are absent. Confirm the original consent/use notices and
permitted reuse; no claim that public availability proves consent for every
intended use.

**Safeguards proposed for institutional approval:** named authorized research
personnel, access-controlled encrypted institutional storage and approved
processing environment, no attempt to identify individuals, no human cohort
arrays on cloud runners, no raw individual-level data or pseudonym crosswalks in
public Git, no additional raw-data mirror or Hugging Face upload by this packet.
Keep analytic tables restricted; release only disclosure-reviewed aggregate
findings and permitted code/metadata. Document secure
backup/retention/destruction using approved institutional policy; no invented
storage approval or retention period. Incident handling through responsible
institution. Study-level provenance and validation on unrelated
technical/synthetic data may continue without accessing cohort outcomes.

**Request:** written classification of whether the precise protocol qualifies
for exemption or requires low-risk/full HREC review and, where applicable,
consent waiver; determine relevant child-data access requirements, any HHS
governance or site authorization, permissible computing/storage and
dissemination conditions. Attach the source rights ledger, [source/overlap
receipt](qualification/t01-identity-covariates-2026-11-23.md), and unfrozen [N1
draft](../conductor/tracks/t07-backend-qualification/n1.md). Record the actual
decision, scope, date, reference, conditions and responsible authority before
disease inference. If exemption is not appropriate, follow the authorized review
route. No application lodged, no exemption, governance, consent waiver, hosting
or device approval claimed.

### 5 December — written determination routing (historical draft)

The operative [NHMRC National Statement
2025](https://www.nhmrc.gov.au/about-us/publications/national-statement-ethical-conduct-human-research-2025)
has applied since 23 June 2026. Read the official PDF pages 8, 37,
104–105 including page images: published/consented public data and
aggregate-only research can fall outside human research; secondary
use still needs consideration of consent, risk and use scope
(3.1.50–51). The institution determines the route. Lower-risk,
pre-receipt identifier removal and explicit non-reidentification/
safeguard commitments can support 5.1.17(a); 5.1.16 excludes
exemption where personal information is used without consent and
requires a consent waiver. No assumption that generic GEO deposit
satisfies 5.1.17(d). Retain the actual institutional decision record.
The [current Flinders application
page](https://staff.flinders.edu.au/research/integrity/human-ethics/apply)
lists ResearchNow Ethics & Biosafety HREC Exempt Form for a
determination, HREC Application Form for lower/higher risk, and
cross-institutional application for existing approved projects.
This is a candidate route if Flinders is the responsible institution;
no appointment, governance or form access inferred. If another
institution is responsible, use its actual process.

**Ready-to-review request text (not submitted):**

Request a written classification for P1, a retrospective secondary
analysis of previously deposited blood DNA methylation research in
molecularly defined KMT2D-associated Kabuki syndrome. The intended
first comparison uses a source-defined GSE97362 discovery subset
and conditional GSE116300 same-platform replication; GSE218186 is
a separately conditional EPIC arm. No new participant recruitment,
biospecimen collection, clinical record access, identification,
treatment, genetic reclassification or individual return of results.
Use only the minimum source data and covariates needed for the
approved contrast; retain original reported molecular decisions.
Confirm whether the stated public source/consent scope and
proposed safeguards permit this study, or whether a lower-risk or
HREC review and consent waiver is required. Confirm the permitted
secure environment, authorised personnel, storage/retention,
approved outputs and whether any other site/governance authorisation
is needed. Rare-disease and paediatric molecular information can
remain identifiable; no attempt to reidentify, no unapproved
cross-source linkage, no individual files/rows or unreviewed small
strata in public repositories, no restricted cohort files in public
GitHub jobs, and only disclosure-reviewed aggregate outputs.
The investigator will verify source/consent conditions, complete
actual applicable review and record all conditions before governed
cohort QC or disease inference. Existing public technical and
invented-data verification does not use a clinical cohort and
does not imply project approval.

**Attach:** [source rights register](dataset-rights.md),
[existing source/admission
decisions](qualification/t02-qc-admission-handoff-2026-12-05.md),
[unfrozen N1](../conductor/tracks/t07-backend-qualification/n1.md).
**Investigator/institution to complete:** responsible institution
and investigator; permitted datasets/use and consent/waiver disposition;
actual processing/storage/access, retention and release policy;
classification, authority, reference/date and conditions; other
site obligations. These are deliberately not pre-attested. The
draft does not request automatic exemption or automatic public
data release. No application, email or third-party contact made.
