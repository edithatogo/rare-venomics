# V01 — source and opportunity register

Initial review: 25 November 2026. Current source reconciliation: 12 December 2026.

Source review remains preliminary N0 input, not a completed systematic search
or scientific admission. Scoped byte and structural receipts now exist for the
selected public versions below; no patient-level overlap has been established.
Each source retains its exact file/version/rights and field/unit limits.

1. Source: [Original eAtlas
   release](https://researchdata.edu.au/venomous-jellyfish-database-223-csiro/1356134)

   Verified or candidate scope: 265 mixed sting/specimen records; primarily
   media compilation; dictionary includes event type, narrative comments,
   hospital, age, site and source context.

   Status / next decision: The [original published CSV and conversion
   README](../../../research/qualification/venomics-evidence-resolution-2026-12-12/v01/README.md)
   are received: 265 records/46 fields. The 265-record/48-field historical service
   is a separate representation. The [header and presence
   audit](../../../research/qualification/v01-issue30-2026-12-12/README.md)
   retains exact names and distinguishes schema absence from blank cells.
   Native XLSX bytes remain unavailable for workbook-property questions; they
   do not block this received-CSV scope. Source keys do not establish unique
   people/events or clinical semantic equivalence.

2. Source: [Expanded eAtlas
   record](https://eatlas.org.au/data/uuid/16904861-53e6-4123-a7bb-781f2429629f),
   [map
   metadata](https://maps.eatlas.org.au/index.html?intro=false&l0=ea_nesp2%3AAU_NESP-TWQ-2-2-3_CSIRO_Venomous-Jellyfish-DB_extract_20181130)

   Verified or candidate scope: 1,081 mixed records; approximately 3,000 records
   in underlying database, some not cleared. Expanded metadata describes
   1883–2017.

   Status / next decision: Ordinary public access has received the exact
   expanded archive and its CSV: 1,081 records/51 fields. The historical service's
   265 identifiers all occur here, with 816 additional identifiers. These versions
   are not independent cohorts; clinical-unit and semantic QC remain open.
   The [matched-source comparison](../../../research/qualification/v01-issue30-2026-12-12/README.md)
   separates schema changes, shared records and additional records. The earlier
   403 remains a historical attempt; native-workbook recovery is a separate gap.

3. Source: [OBIS](https://obis.org/dataset/a70a7d6c-3e01-4891-9530-1f2e3a283dab)

   Verified or candidate scope: Public biodiversity representation of same
   source; metadata says 1998–2017, unlike expanded map.

   Status / next decision: The [three exact CSIRO occurrence
   versions](../../../research/qualification/venomics-evidence-resolution-2026-12-12/v01/README.md)
   1.0, 1.10 and 1.11 retain the expanded source's 1,081 keys. Event/person
   identifiers remain unpopulated. This verifies those provider representations,
   not every OBIS product or an independent clinical cohort. Retain product-
   specific date coverage and rights.

4. Source: [Forecasting
   code](https://researchdata.edu.au/r-code-analysis-223-csiro/1360980)

   Verified or candidate scope: Prior R analysis using a Queensland extract,
   dates and locations; some underlying inputs not cleared.

   Status / next decision: Exact public code/README provenance is received in
   the [source-version receipt](../../../research/qualification/v01-eatlas-event-source-2026-12-10.json).
   Its separate `VJD_records_EXTRACT_20180802_QLD.csv` input remains unreleased
   under the catalogue's stated additional-permission condition. Catalogue
   CC BY3.0 AU versus README CC BY4.0 licensing is unresolved; no code execution
   or redistribution is claimed, and the acquired public extract is not assumed
   equivalent.

5. Source: [Little and Mulcahy
   1998](https://www.mja.com.au/journal/1998/169/11/years-experience-irukandji-envenomation-far-north-queensland)

   Verified or candidate scope: 62 ED patients in 1996.

   Status / next decision: [Full-text
   reconciliation](../../../research/qualification/v01-issue30-2026-12-12/primary-publication-reconciliation.json)
   establishes two-facility recruitment and explicitly reported reuse of 30
   earlier published cases. Exact membership in later series or eAtlas remains
   unknown; retain the published 62-patient count and separate re-presentation.

6. Source: [Huynh et al. 2003](https://pubmed.ncbi.nlm.nih.gov/12492390/)

   Verified or candidate scope: 128 marine sting presentations, 116 syndrome
   cases, 50 skin-scraping participants from 2001–02; species and clinical
   findings.

   Status / next decision: Full text resolves selected scraping/testing and
   care-disposition denominators in the reconciliation above. The 50-person
   component is not an additional cohort. Calendar/site overlap with 2013 is
   supported; individual membership remains unknown.

7. Source: [Carrette and Seymour
   2013](https://pubmed.ncbi.nlm.nih.gov/23508658/)

   Verified or candidate scope: Historical Barnes accounts 1942–67 and Cairns ED
   1995–2007; prior seasonality and severity analysis.

   Status / next decision: Official full text identifies 347 selected hospital
   envenomations; Barnes dates contribute to temporal analysis. Outcome-specific
   measurement denominators differ. The reconciliation above retains those
   counts and visual verification. Do not pool with earlier Cairns studies or
   infer eAtlas membership from common place, period or cited publications.

8. Source: SLSQ incident data; AIHW aggregate marine injury statistics; APSI
   poisoning surveillance; original hospital/retrieval cohorts

   Verified or candidate scope: Complementary ascertainment and healthcare
   utilisation.

   Status / next decision: Public aggregate sources versus governed event-level
   access remain distinct; no request or linkage performed. The AIHW Contact with
   animals 2021–22 workbook is privately received, and its reviewed table-only
   projection was published under PR #194 and verified in [PR #200 receiving](../../../research/qualification/pr200-main-publication-independent-receiving-2026-12-10.json).
   The logo-bearing original remains outside public mirroring.

9. Source: [VenomSeq
   GSE126575](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575)

   Verified or candidate scope: Public 192 sample IMR-32 human cell-line
   experiment; 25 venoms, time points, controls; not Irukandji clinical data.

   Status / next decision: Candidate for separate host-response reproduction;
   verify species, replicate/plate independence and original publication overlap
   before N1.

10. Source: [O'Hara et al. 2026](https://doi.org/10.1016/j.toxicon.2026.109305)

    Verified or candidate scope: Published life-stage and temperature-associated
    Carukia barnesi venom observations; authors state data on request.

    Status / next decision: Hold reanalysis pending authorised access;
    publication findings can inform context, not prove individual severity.

11. Source: [UQ thesis 10.14264/89cc2ac](https://doi.org/10.14264/89cc2ac)

    Verified or candidate scope: Crossref identifies Nolan's PhD dissertation;
    corrected on 29 November from the earlier unverified genome-deposit label.

    Status / next decision: Underlying molecular deposit identifiers, files and
    rights remain unverified. See the [V02 source
    assessment](../v02-comparative-venomics/feasibility.md).

12. Source: Morbakka assembly GCA_003991215.1; Alatina PRJNA312373; published
    Chironex studies and comparative cubozoan genomes

    Verified or candidate scope: Candidate molecular reference context. Alatina
    is a transcriptome project; Morbakka metadata includes an assembly specimen
    and pooled developmental samples.

    Status / next decision: V02 records actual BioSample metadata, shared
    specimens and pooling. Molecular artifacts, measured-venom pairing, clinical
    linkage and scientific admission remain unqualified.

Candidate publication bundles: (1) incremental clinical information,
ascertainment and validated extraction (combine with source reconciliation
unless separately substantial); (2) independently justified comparative
host-response analyses; (3) clinically motivated concordance of existing
species/molecular/clinical evidence; (4) a reusable data resource only if
substantial additional value and rights allow. Provisional clinical journals
Emergency Medicine Australasia/Clinical Toxicology, toxinology journals
Toxicon/Toxicon: X, methods/resource journals only if distinct. Report new
contributions with relevant reproduction, uncertainty and negative results.
Recheck N0/N1/N2/N3 rather than asserting absence of prior work.

Historical 25 November intake: [programmatic bibliographic retrieval and
aggregate metadata
release](acquisition.md). Original 2017 catalogue reviewed, public-source
attribution retained; expanded direct endpoint returned HTTP 403 on 25 November.
AIHW benchmark 91 Irukandji hospitalisations and 121 all jellyfish
hospitalisations in 2021–22, episode-level aggregates only; the supplementary
workbook was not acquired. See the separate candidate manifest; no clinical
rows, raw sequences or inference admitted.

26 November: the [bounded clinical publication
reconciliation](../../../research/literature/2026-11-26-v01-reconciliation.json)
adds 12 source-verified bibliographic records with abstract-level design/overlap
notes. The custodian's [public eAtlas
share](https://nextcloud.eatlas.org.au/apps/sharealias/a/au-nesp-twq-2-2-3-venomous-jellyfish-db-20181130)
resolves to the named 20181130 archive landing page, not verified ZIP bytes. The
[AIHW later
report](https://www.aihw.gov.au/reports/injury/contact-with-living-things)
identifies H16 and a collection-method break between 2016–17 and 2017–18;
inspect its actual workbook and definitions rather than assuming equivalent
Irukandji coding or a continuous time series.

29 November: the [identification and denominator
refinement](../../../research/literature/2026-11-29-v01-identification-refinement.json)
adds full-source checks for the two existing Thai reports. Preserve genus-level
Morbakka identification, broad tentacle groups, repeated pain descriptions and
possible report overlap. The [V02
reconciliation](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
applies these limits to animal-reference linkage. The 26 November abstract-only
receipt remains unchanged; clinical comparison and N1 remain open.

30 November: the [original source dictionary
receipt](../../../research/qualification/v01-eatlas-original-dictionary-2026-11-30.json)
identifies the October 2017 workbook by its exact published filename and
distinguishes its 46 documented field names from verified CSV/Excel headers. The
report names LOCATION_PRECISION and NAUSEA, while the original ARDC dictionary
names LOCATION_ACCURACY and NAUSEA_VOMITING. Preserve these two unresolved
source-schema discrepancies; do not assume a rename or identical clinical
meaning. The later archive alias does not verify the historical workbook. V02
animal identification remains a separate linkage requirement. No source event
data or publication changes.
