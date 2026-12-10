# V01 — preliminary source and opportunity register (25 November 2026)

Source review is preliminary N0 input, not a completed systematic search, byte
receipt or admission. No source-level patient overlap has been established. Each
entry requires exact file/version/rights and field/unit checks where used.

| Source | Verified or candidate scope | Status / next decision |
| --- | --- | --- |
| [Original eAtlas release](https://researchdata.edu.au/venomous-jellyfish-database-223-csiro/1356134) | 265 mixed sting/specimen records; primarily media compilation; dictionary includes event type, narrative comments, hospital, age, site and source context. | Metadata observed; obtain bytes and original identifiers. |
| [Expanded eAtlas record](https://eatlas.org.au/data/uuid/16904861-53e6-4123-a7bb-781f2429629f), [map metadata](https://maps.eatlas.org.au/index.html?intro=false&l0=ea_nesp2%3AAU_NESP-TWQ-2-2-3_CSIRO_Venomous-Jellyfish-DB_extract_20181130) | 1,081 mixed records; approximately 3,000 records in underlying database, some not cleared. Expanded metadata describes 1883–2017. | Direct catalogue returned HTTP 403 in this review; no CSV bytes or actual source counts. Verify difference against original release. |
| [OBIS](https://obis.org/dataset/a70a7d6c-3e01-4891-9530-1f2e3a283dab) | Public biodiversity representation of same source; metadata says 1998–2017, unlike expanded map. | Reconcile date/record coverage and rights; not independent clinical data. |
| [Forecasting code](https://researchdata.edu.au/r-code-analysis-223-csiro/1360980) | Prior R analysis using a Queensland extract, dates and locations; some underlying inputs not cleared. | Reconcile published model/inputs and release overlap; benchmark, not automatic novelty. |
| [Little and Mulcahy 1998](https://www.mja.com.au/journal/1998/169/11/years-experience-irukandji-envenomation-far-north-queensland) | 62 ED patients in 1996. | Study-level overlap plausible with later hospital series; exact membership unknown. |
| [Huynh et al. 2003](https://pubmed.ncbi.nlm.nih.gov/12492390/) | 128 marine sting presentations, 116 syndrome cases, 50 skin-scraping participants from 2001–02; species and clinical findings. | Important benchmark; overlaps calendar of 2013 series, exact membership unknown. |
| [Carrette and Seymour 2013](https://pubmed.ncbi.nlm.nih.gov/23508658/) | Historical Barnes accounts 1942–67 and Cairns ED 1995–2007; prior seasonality and severity analysis. | Not an independent cohort by default. Reconcile methods/outcomes against actual eAtlas data. |
| SLSQ incident data; AIHW aggregate marine injury statistics; APSI poisoning surveillance; original hospital/retrieval cohorts | Complementary ascertainment and healthcare utilisation. | Public aggregate sources versus governed event-level access must be distinguished; no request or linkage performed. |
| [VenomSeq GSE126575](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575) | Public 192 sample IMR-32 human cell-line experiment; 25 venoms, time points, controls; not Irukandji clinical data. | Candidate for separate host-response reproduction; verify species, replicate/plate independence and original publication overlap before N1. |
| [O'Hara et al. 2026](https://doi.org/10.1016/j.toxicon.2026.109305) | Published life-stage and temperature-associated Carukia barnesi venom observations; authors state data on request. | Hold reanalysis pending authorised access; publication findings can inform context, not prove individual severity. |
| [UQ thesis 10.14264/89cc2ac](https://doi.org/10.14264/89cc2ac) | Crossref identifies Nolan's PhD dissertation; corrected on 29 November from the earlier unverified genome-deposit label. | Underlying molecular deposit identifiers, files and rights remain unverified. See the [V02 source assessment](../v02-comparative-venomics/feasibility.md). |
| Morbakka assembly GCA_003991215.1; Alatina PRJNA312373; published Chironex studies and comparative cubozoan genomes | Candidate molecular reference context. Alatina is a transcriptome project; Morbakka metadata includes an assembly specimen and pooled developmental samples. | V02 records actual BioSample metadata, shared specimens and pooling. Molecular artifacts, measured-venom pairing, clinical linkage and scientific admission remain unqualified. |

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

Updated intake: [programmatic bibliographic retrieval and aggregate metadata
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
