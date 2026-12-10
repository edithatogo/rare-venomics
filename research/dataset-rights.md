# Dataset reuse, redistribution and Hugging Face assessment

Reviewed **22 November 2026**. This is a bounded primary-source assessment of
the atlas seeds and named technical/cell-model leads. It covers **29 accession
records**, including SuperSeries and subseries that are **not additional
independent cohorts**. The machine-readable evidence is in
[registries/dataset-rights.json](registries/dataset-rights.json); the governing
intake and hosting decisions are in
[source-access-ethics.md](source-access-ethics.md) and
[resources-hosting-reuse.md](resources-hosting-reuse.md). This review requested
no original consent forms, made no institutional ethics determination and
performed no public upload. Actual file retrieval and administrative checks are
recorded in the [initial source
receipt](qualification/initial-source-receipt.md) and [structured
receipt](qualification/initial-source-receipt.json); this source-rights document
does not overwrite those observed results.

## Decision

The publicly released GEO datasets have a **positive basis for access, research
reuse and distribution**. The source review did not identify a notice forbidding
the proposed secondary methylation/expression research in the reviewed material.
They should not all remain labelled “permission unknown” merely because an
individual Creative Commons licence or private consent form was not retrieved.

This does **not** make every proposed Hugging Face artifact automatically
cleared. Record the exact source material, retained notices, disclosure risk and
institutional hosting/research decision separately. A missing fact remains
unknown, rather than evidence of a prohibition. The most useful immediate public
artifact is the atlas's own accession/provenance/rights catalogue. The most
useful later public artifacts are documented aggregate effects, QC summaries,
analysis specifications and software benchmarks. Participant-level matrices can
also be candidates; their release decision needs to be made for the actual
artifact.

For the initial **GSE97362, GSE116300 and GSE218186** intake, no contrary notice
was found that would forbid downloading public IDATs for bounded
integrity/header checks. That administrative verification need not be blocked by
an unissued institutional determination about the later scientific analysis or
public cloud hosting.

## Repository policy and article licences are different evidence

1. Source: [GEO
   disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html)

   Evidence checked: Short source excerpt: “NCBI places no restrictions on the
   use or distribution of the data contained in the GEO database.” The same page
   preserves source-owner IP claims.

   Consequence: Positive use/distribution evidence. GEO cannot waive an actual
   third-party restriction.

2. Source: [GEO FAQ](https://www.ncbi.nlm.nih.gov/geo/info/faq.html)

   Evidence checked: Public records may be accessed, downloaded and reused.
   Submitters, including non-NIH submitters, must have appropriate permission
   for fully public release.

   Consequence: Public deposition is meaningful consent/release evidence; do not
   routinely demand unpublished consent forms or new author permission.

3. Source: [GEO citation
   guidance](https://www.ncbi.nlm.nih.gov/geo/info/linking.html)

   Evidence checked: Original publication, repository and accession should be
   cited.

   Consequence: Preserve accession-level attribution and provenance in every
   derivative.

4. Source: [Hugging Face terms](https://huggingface.co/terms-of-service), “Your
   Content”

   Evidence checked: Uploader must possess the necessary rights; service and
   public-repository licences permit hosting and further use. Existing customary
   licences are retained.

   Consequence: Choose a truthful dataset-card licence and preserve notices. A
   public upload grants broad downstream use through the service; private
   visibility does not create source permission.

5. Source: [EMBL-EBI terms](https://www.ebi.ac.uk/about/terms-of-use/), revised
   14 October 2026

   Evidence checked: EBI adds no restrictions beyond original owners' terms
   unless resource-specific terms apply.

   Consequence: Positive repository policy, but do not infer an exact legacy
   PRIDE licence.

6. Source: [PRIDE resources in
   2022](https://academic.oup.com/nar/article/50/D1/D543/6415112)

   Evidence checked: PRIDE describes the move toward CC0 for prospective
   submissions from 2020; earlier submissions lacked a uniform licence.

   Consequence: **PXD003403, submitted in 2016, cannot be labelled CC0 from the
   later policy alone.**

An article's **CC BY**, **CC BY-NC** or **CC BY-NC-ND** notice governs material
within its scope. It does not by itself settle the separate GEO archive's
licence. For example, the CC BY-NC-ND article associated with GSE97362 does not
itself prohibit independent analysis of its publicly deposited numerical arrays.
Conversely, a CC BY article does not automatically make every reused external
dataset CC BY.

Three reviewed papers—GSE125367, GSE86833 and GSE92580—explicitly state that a
CC0 waiver covers data made available in the article unless otherwise indicated.
This is favourable additional evidence for those materials. Preserve exceptions
and do not extend the waiver to unrelated third-party inputs.

## Per-accession evidence and disposition

**GEO-supported** below means publicly released source data have affirmative
repository reuse/distribution support and no contrary notice was found in the
material reviewed. It is a source-level finding, not a claim that every archive
was opened or that institutional research review is complete.

**Conditional HF** means raw/Bronze and participant-level Silver are
distribution candidates after exact-file notices and actual disclosure/hosting
decisions are recorded. **Aggregate candidate** means original Gold results may
be released after an artifact-specific assessment; aggregation alone does not
confer a licence or guarantee non-identifiability.

### Initial Kabuki and Sotos sources

1. Accession:
   [GSE97362](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362)

   Primary publication and article rights: [Butcher 2017,
   PMID28475860](https://pubmed.ncbi.nlm.nih.gov/28475860/);
   [PMC5420353](https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/). **Article CC
   BY-NC-ND 4.0.**

   Published ethics/release evidence: Informed consent under SickKids REB
   0019980189. Diagnostic validation samples described as anonymised.

   Source reuse and HF status: GEO-supported; conditional HF raw/Silver;
   aggregate candidate.

   Concrete remaining work: Preserve exact-file notices; select molecularly
   confirmed KMT2D subset; establish shared-control/participant overlap; avoid
   publishing extra person-level phenotypes unnecessarily.

2. Accession:
   [GSE116300](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)

   Primary publication and article rights: [Sobreira,
   PMID29255178](https://pubmed.ncbi.nlm.nih.gov/29255178/);
   DOI10.1038/s41431-017-0023-0. **No open article licence established** by PMC
   rights.

   Published ethics/release evidence: GEO source is publicly released. Specific
   article ethics/consent section was not retrieved through PMC OAI/publisher
   access in this audit.

   Source reuse and HF status: GEO-supported; no observed
   download/integrity-check prohibition; conditional HF raw/Silver; aggregate
   candidate.

   Concrete remaining work: Document clinical versus molecular eligibility,
   synthetic controls and relatives; article-section uncertainty is recorded,
   not converted to a data prohibition. Exact-file notices remain relevant.

3. Accession:
   [GSE218186](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186)

   Primary publication and article rights: [Hildonen,
   PMID36705342](https://pubmed.ncbi.nlm.nih.gov/36705342/); [Wiley
   DOI10.1111/cge.14304](https://onlinelibrary.wiley.com/doi/10.1111/cge.14304).
   Publisher marks **Open Access**, specific CC licence not recovered.

   Published ethics/release evidence: Danish H-22050775 and Italian
   1702_OPBG_2018 ethics approvals. Data availability explicitly identifies
   GSE218186 for raw IC1 data and GSE97362 for reused public data.

   Source reuse and HF status: GEO-supported for the released IC1; conditional
   HF raw/Silver; aggregate candidate.

   Concrete remaining work: Do not import IC2 as an open raw cohort. The main
   article does not establish why IC2 raw data were not declared public;
   “withheld for ethical reasons” is not verified here.

4. Accession:
   [GSE74432](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE74432)

   Primary publication and article rights: [Choufani,
   PMID26690673](https://pubmed.ncbi.nlm.nih.gov/26690673/);
   [PMC4703864](https://pmc.ncbi.nlm.nih.gov/articles/PMC4703864/). Article **CC
   BY 4.0**.

   Published ethics/release evidence: Parent informed consent, age-appropriate
   assent and SickKids REB approval; accession explicitly stated.

   Source reuse and HF status: GEO-supported; conditional HF raw/Silver;
   aggregate candidate.

   Concrete remaining work: Separate blood/fibroblasts, Sotos/Weaver/control
   labels and reused samples; inspect exact source notices.

5. Accession:
   [GSE191276](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191276)

   Primary publication and article rights: [Brennan,
   PMID35094088](https://pubmed.ncbi.nlm.nih.gov/35094088/);
   [PMC9262396](https://pmc.ncbi.nlm.nih.gov/articles/PMC9262396/). **Article CC
   BY-NC 4.0.**

   Published ethics/release evidence: Written informed consent and IRB approval
   reported.

   Source reuse and HF status: GEO-supported; conditional HF raw/Silver;
   aggregate candidate.

   Concrete remaining work: Three Sotos cases, three individual controls and one
   pooled parental sample. Pooled DNA is not an independent participant.
   Preserve family/pooled provenance.

6. Accession:
   [GSE191274](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274)

   Primary publication and article rights: Same Brennan publication and article
   licence.

   Published ethics/release evidence: Same reported written consent/IRB
   approval; public count data and linked SRA records.

   Source reuse and HF status: GEO-supported counts; raw SRA needs run-level
   source verification. Conditional HF matrices; aggregate candidate.

   Concrete remaining work: Establish exact methylation–RNA pairing. Raw
   sequence files and variant-bearing outputs have distinct disclosure
   implications from count summaries.

GSE191277 is the parent SuperSeries for the two Brennan assays, not an extra
independent cohort.

### Additional disease sources

1. Accession:
   [GSE128801](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE128801)

   Publication / article rights: [Jeffries,
   PMID31160375](https://pubmed.ncbi.nlm.nih.gov/31160375/),
   DOI10.1101/gr.243584.118,
   [PMC6633263](https://pmc.ncbi.nlm.nih.gov/articles/PMC6633263/). Article CC
   BY4; separate GEO file terms retained.

   Ethics and bounded source evidence: Direct GEO metadata and [file
   listing](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE128nnn/GSE128801/suppl/)
   verified: public 19 May2019, 12 blood 450K records; IDAT archive 282.1 MB,
   beta matrix 27.3 MB, intensities 29.7 MB. Article reports informed consent
   under regional protocols.

   Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
   raw/Silver; aggregate candidate. Related pedigree includes four affected
   children and their mosaic father: not twelve independent affected people. The
   paper's additional 15 unrelated EPIC TBRS cases are not represented by this
   twelve-record 450K deposit. No archive transferred in this additional review.

2. Accession:
   [GSE120428](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE120428)

   Publication / article rights: [Heyn,
   PMID30478443](https://pubmed.ncbi.nlm.nih.gov/30478443/),
   DOI10.1038/s41588-018-0274-x,
   [PMC6520989](https://pmc.ncbi.nlm.nih.gov/articles/PMC6520989/). PMC supplies
   a Nature academic-use article notice; no CC licence established.

   Ethics and bounded source evidence: Direct GEO metadata and [file
   listing](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE120nnn/GSE120428/suppl/)
   verified: public 26 November2018, 13 EPIC assays, IDAT archive 342.5 MB.
   Written family consent, Scottish 04:MRE00/19 and Cincinnati 2014-5919
   approvals reported.

   Reuse / HF assessment and unresolved facts: GEO-supported **public arrays**;
   conditional HF raw/Silver; aggregate candidate. Blood/fibroblasts, repeated
   patient assays, DNMT3A-overgrowth and PCNT comparators are mixed. Human
   exome/RNA-seq/RRBS/ChIP-seq from this study are controlled EGA material and
   are excluded from the no-application assessment.

3. Accession:
   [GSE167230](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE167230)

   Publication / article rights:
   [PMID33916664](https://pubmed.ncbi.nlm.nih.gov/33916664/),
   DOI10.3390/ijms22073735,
   [PMC8038329](https://pmc.ncbi.nlm.nih.gov/articles/PMC8038329/); CC BY4
   article.

   Ethics and bounded source evidence: Public seven-record deposit. The
   retrieved article body did not expose ethics/consent back matter; the
   publisher retrieval did not resolve it.

   Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
   raw/Silver; aggregate candidate. Only seven newly deposited cases and no
   independent controls in this accession. Reused external cohorts require their
   own rights/provenance rows.

4. Accession:
   [GSE66552](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE66552)

   Publication / article rights:
   [PMID26166478](https://pubmed.ncbi.nlm.nih.gov/26166478/),
   DOI10.1016/j.ajhg.2015.05.019. No open article licence established by PMC.

   Ethics and bounded source evidence: Public GEO release; article consent text
   not retrieved through PMC OAI.

   Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
   raw/Silver; aggregate candidate. Review exact file notices and person/family
   metadata; article copyright is not a separate GEO prohibition.

5. Accession:
   [GSE125367](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE125367)

   Publication / article rights:
   [PMID31288860](https://pubmed.ncbi.nlm.nih.gov/31288860/),
   DOI10.1186/s12920-019-0555-y,
   [PMC6617651](https://pmc.ncbi.nlm.nih.gov/articles/PMC6617651/). CC BY4
   article and explicit CC0 data waiver within stated scope.

   Ethics and bounded source evidence: Informed consent under SickKids
   REB1000038847.

   Reuse / HF assessment and unresolved facts: GEO-supported plus favourable
   explicit data-waiver evidence. Conditional raw/Silver, aggregate candidate.
   Separate known cases, uncertain variant cases and controls; preserve
   exceptions to data waiver.

6. Accession:
   [GSE152427](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152427)

   Publication / article rights: [ADNP study,
   PMID32758449](https://pubmed.ncbi.nlm.nih.gov/32758449/),
   DOI10.1016/j.ajhg.2020.07.003. No open article licence established by PMC.

   Ethics and bounded source evidence: Public source. Article consent text and
   explicit article accession statement not retrieved; title/source
   correspondence supports linkage.

   Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
   raw/Silver; aggregate candidate. Inspect raw archive contents and establish
   family/mutation-class mapping.

7. Accession:
   [GSE152421](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152421)

   Publication / article rights: Same ADNP article.

   Ethics and bounded source evidence: Public counts and SRA links; original
   article full text unavailable through PMC OAI.

   Reuse / HF assessment and unresolved facts: GEO-supported counts, conditional
   matrix release. Verify SRA notices and paired donors before a combined
   dataset.

8. Accession:
   [GSE221644](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE221644)

   Publication / article rights:
   [PMID36963449](https://pubmed.ncbi.nlm.nih.gov/36963449/),
   DOI10.1016/j.clim.2023.109299. Specific article licence unresolved.

   Ethics and bounded source evidence: Public PBMC EPIC deposit; original
   consent/ethics statement not retrieved.

   Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
   raw/Silver; aggregate candidate. Minimise rare genotype, detailed phenotype
   and family linkage in public derivatives; inspect notices.

9. Accession:
   [GSE269416](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE269416)

   Publication / article rights:
   [PMID39107278](https://pubmed.ncbi.nlm.nih.gov/39107278/),
   DOI10.1038/s41467-024-50159-6,
   [PMC11303402](https://pmc.ncbi.nlm.nih.gov/articles/PMC11303402/). CC BY4
   article.

   Ethics and bounded source evidence: Written parent/guardian consent and local
   approvals at participating institutions reported. Photo-publication consent
   is a separate statement.

   Reuse / HF assessment and unresolved facts: GEO-supported released subset;
   conditional HF raw/Silver; aggregate candidate. **290 public assay records
   are not the entire 582-person study.** Do not extend this assessment to
   unpublished/controlled sequencing or photographs.

10. Accession:
    [GSE261305](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE261305)

    Publication / article rights:
    [PMID39116277](https://pubmed.ncbi.nlm.nih.gov/39116277/),
    DOI10.2215/CJN.0000000000000474. No open article licence established by PMC.

    Ethics and bounded source evidence: Public kidney NanoString deposit;
    article consent/waiver not retrieved.

    Reuse / HF assessment and unresolved facts: GEO-supported; conditional HF
    matrices; aggregate candidate. Native/allograft clinical linkage and
    targeted-panel scope must be recorded.

11. Accession:
    [PXD003403](https://proteomecentral.proteomexchange.org/cgi/GetDataset?ID=PXD003403)

    Publication / article rights: [PRIDE-indexed
    record](https://data.niaid.nih.gov/resources?id=pxd003403), released
    May2016. Exact project/file licence unresolved.

    Ethics and bounded source evidence: Nonhuman king-cobra venom, not
    participant/host-response data. Legacy public transfer remains untested.

    Reuse / HF assessment and unresolved facts: Public scientific-reuse
    candidate; **hold raw/Silver mirror decision pending exact legacy terms**.
    New original aggregate outputs are candidates. Do not infer CC0 from a
    generic 2024 PX agreement link or PRIDE's prospective post-2020 policy.

GSE152428 is the ADNP parent SuperSeries, not an additional independent cohort.

### Technical and later cell-model leads

1. Accessions:
   [GSE86829](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86829) /
   [GSE86831](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86831),
   parent
   [GSE86833](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86833)

   Primary evidence: [Pidsley,
   PMID27717381](https://pubmed.ncbi.nlm.nih.gov/27717381/),
   [PMC5055731](https://pmc.ncbi.nlm.nih.gov/articles/PMC5055731/),
   DOI10.1186/s13059-016-1066-1. Article CC BY4 with explicit CC0 data waiver.
   Written maternal consent for five newborn bloodspot cards for epigenetic
   studies.

   Rights/HF position and limit: GEO-supported; conditional human raw/Silver;
   aggregate technical benchmark candidate. Keep newborn bloodspots, primary
   patient fibroblasts and established cell lines distinct. These are paired
   assays, not disease controls or independent participants per record.

2. Accessions:
   [GSE92580](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92580),
   subseries
   [GSE92577](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92577) /
   [GSE92579](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92579)

   Primary evidence: [Kling,
   PMID28392843](https://pubmed.ncbi.nlm.nih.gov/28392843/),
   [PMC5379646](https://pmc.ncbi.nlm.nih.gov/articles/PMC5379646/),
   DOI10.1186/s13148-017-0333-7. Article CC BY4 with explicit CC0 data waiver.
   Parental consent and public GEO deposition explicitly stated.

   Rights/HF position and limit: GEO-supported; conditional raw/Silver;
   aggregate technical benchmark candidate. Nine fresh-frozen specimens plus
   three FFPE specimens have cross-array measurements; **not 12 independent
   patient observations by assumption**. The rights workstream verified the
   SuperSeries archive listing; the literature workstream separately checked
   subseries sizes.

3. Accessions:
   [GSE289159](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE289159)

   Primary evidence: [Cuvertino,
   PMID40971994](https://pubmed.ncbi.nlm.nih.gov/40971994/),
   [PMC12468740](https://pmc.ncbi.nlm.nih.gov/articles/PMC12468740/),
   DOI10.1371/journal.pgen.1011608. Article CC BY4. HipSci/NIHR/local ethics and
   adult/parent consent reported.

   Rights/HF position and limit: GEO RNA/count listing verified;
   source-supported later lead. Conditional matrices/raw reads after file and
   donor-disclosure checks. Cell-line provision terms and public molecular-data
   terms must not be conflated.

4. Accessions:
   [GSE289158](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE289158)

   Primary evidence: Companion accession declared by the Cuvertino article;
   project includes H3K4me1 ChIP-seq.

   Rights/HF position and limit: Direct modality/file inventory not retrieved
   successfully. **Do not call download-verified or a methylation-array
   cohort.** Direct source/file qualification precedes an HF release decision.

5. Accessions:
   [GSE299394](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE299394)

   Primary evidence: [Wheeler,
   PMID41456056](https://pubmed.ncbi.nlm.nih.gov/41456056/),
   [PMC12853687](https://pmc.ncbi.nlm.nih.gov/articles/PMC12853687/),
   DOI10.1186/s13072-025-00650-1. Article CC BY4; accession explicitly named in
   array methods.

   Rights/HF position and limit: Engineered-cell discovery lead. Direct
   source/file inventory, line origin and exact notices not qualified. HF
   decision pending these checks.

6. Accessions:
   [GSE301386](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE301386)

   Primary evidence: Wheeler article explicitly deposits CUT&RUN here. Direct
   [GEO
   metadata](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE301386&targ=self&form=text&view=quick)
   and [file
   listing](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE301nnn/GSE301386/suppl/)
   verified: public 14 July2025, 15 assays, 1.0G listed archive. All 15 sample
   metadata identify wild-type H1 (WA01), bigWig tracks and SRA links.

   Rights/HF position and limit: GEO-supported reference data; conditional
   source-track/Silver distribution, aggregate candidate. IgG, H3K4me1, H3K4me3,
   H3K27me3 and H2AK119ub each have three labelled replicates. **Reference
   occupancy, not patient arrays or mutant-rescue evidence.** No
   archive/sequence transfer or SRA-run file validation; the name RAW.tar does
   not establish FASTQ contents.

7. Accessions:
   [GSE309381](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE309381)

   Primary evidence: Wheeler's Data Availability explicitly maps this accession
   to RNA-seq; article linkage now verified.

   Rights/HF position and limit: Direct GEO source/file inventory remains
   unqualified. Keep distinct from GSE299394 arrays and GSE301386 wild-type
   CUT&RUN. Verify released files and notices before admission.

The Wheeler article already reuses GSE191276 (Sotos), GSE128801 (TBRS) and
GSE120428 (HESJAS), and names GSE301386 for CUT&RUN. GSE128801, GSE120428 and
GSE301386 now have official source-listing/rights qualification in this
register; file transfer and scientific admission remain pending. Evaluate these
sources before fixing the next disease/model-layer priority, rather than
treating the seven-record GSE167230 deposit as the complete TBRS opportunity.
This adds evidence, not an automatic commitment to run all three.

**Scope of public HESJAS material:** the Heyn article places human exomes in EGA
EGAS00001003231 and human RNA-seq/RRBS/ChIP-seq in EGAS00001003232 with
controlled access to protect sequence-data confidentiality. The public GSE120428
array release remains a distinct source. Neither the article's reuse notice nor
the public arrays release those controlled companion modalities. Parent
GSE120558 also includes other processed and mouse material; do not equate the
whole SuperSeries with an open, matched human multiomics cohort.

A further published 450K/EPICv1/EPICv2 paediatric technical cohort (Lussier
2024,
[DOI10.1186/s13148-024-01761-4](https://link.springer.com/article/10.1186/s13148-024-01761-4))
requires Drakenstein approval according to the separate literature workstream.
It should not be added as a no-application raw-data seed. Public aggregate
annotations from a study may have a different status from its participant-level
arrays.

## What to store in each medallion layer

1. Artifact: Accession/source catalogue, own factual summaries and derived
   schema

   Recommended default: Public Git/HF candidate now; no participant matrices
   needed

   Required recorded evidence: Sources, review date, evidence limitations,
   honest licence for original catalogue. Link to article text rather than
   copying full abstracts or papers.

2. Artifact: Bronze original archives

   Recommended default: Keep a local/institutionally approved cache first; HF
   mirror is optional, not required for reproducibility

   Required recorded evidence: Exact source URL, file hash/size, original
   notices, source-policy basis, actual hosting/disclosure decision. Keep source
   archive intact.

3. Artifact: Silver cleaned matrices

   Recommended default: Arrow/Parquet may improve interchange, but do not change
   rights or make rare-disease data anonymous

   Required recorded evidence: Derivation lineage, retained notices,
   participant/assay distinction, minimal metadata and specific release
   decision.

4. Artifact: Gold DMP/DMR effects, pathway/module results and QC summaries

   Recommended default: Strongest public-output candidates

   Required recorded evidence: Show what was aggregated, which sources
   contributed and whether a result or model exposes participant-linked
   information. Preserve relevant input notices.

5. Artifact: Model weights, embeddings, individual prediction scores

   Recommended default: Assess as their own output class

   Required recorded evidence: Do not assume “model” or “Gold” implies safe
   release. Avoid public individual scores unless explicitly intended and
   justified.

6. Artifact: Withheld/controlled/request-only data

   Recommended default: Exclude from the no-application seed path

   Required recorded evidence: Source access conditions; a private HF repository
   is not an exemption from those conditions.

A project-level source manifest can describe all layers while the data remain in
their original repositories or approved storage. A medallion design does **not**
require copying every layer to Hugging Face. Prefer a reproducible manifest and
accession-level downloads over an unnecessary public mirror.

## Completing source intake without inventing clearance

The initial track should store independent status fields for:

1. **Source public release**: accession verified and no application required for
   listed material.
2. **File integrity verification**: exact file fetched, hash and format checked;
   applies only to the tested file.
3. **Source reuse/distribution assessment**: policy plus source-specific notices
   and published consent/release evidence, including unresolved scope.
4. **Institutional research pathway**: documented exemption/review/governance
   decision, if the responsible institution requires it for the actual protocol.
5. **Scientific eligibility**: diagnosis, tissue, controls, assay independence
   and QC.
6. **Artifact release**: explicit decision for each intended public file or
   output.

This audit completes the bounded source-level assessment; it cannot issue the
institution's determination or certify every future artifact. Carry the
remaining facts as named follow-up tasks, rather than making the track depend on
hypothetical author permission or private consent forms that have not been shown
to be necessary. Recheck notices at download and publication/release time, and
record changed source terms alongside the literature/novelty refresh.

## Evidence limits

The assessment used official GEO indexes/pages, PubMed/PMC metadata and rights
APIs, rights-eligible PMC article bodies, publisher pages, EMBL-EBI/PRIDE policy
and Hugging Face terms. Some PMC bodies omit ethics/data-availability back
matter; PMC retrieval availability is not the same as publisher open access.
Bounded article text or an inaccessible publisher page is explicitly marked
where it prevented a finding.

No absence-of-restriction finding is presented as a warranty that an unseen file
contains no notice. Conversely, an unseen notice is not treated as an actual
restriction. Dataset provenance and file checks are more informative next steps
than repeating a generic “all permissions unknown” status.

The [companion JSON register](registries/dataset-rights.json) contains one row
per accession and distinct article-licence, source-use, raw/Silver/Gold,
institutional-status and unresolved-fact fields. This integration applies
Ponytail's existing-file-first approach: reuse the repository's intake/hosting
policies, retain one source register and add no data service, custom rights
engine or new approval dependency.

## Additional paired reference and API update

**GSE154566** is now included, with official API and downloaded manifest
evidence for 233 paired blood specimens from 117 families (466 paired assay
rows), within a larger 1,177-assay series. Only metadata and a small range of
the raw archive were transferred. [Paired
review](qualification/paired-calibration-review-2026-11-22.md). The current
PRIDE API declares **EBI terms of use** for PXD003403; this does not establish a
CC0 release. The API catalogue provides exact response provenance for all 29
source records.
