# eAtlas clinical semantic codebook

The limitation column describes what a header or populated field alone cannot
establish. Explicit clinical information may still occur outside its expected
field; the selected literal review records that information separately.

This codebook covers all 51 actual expanded-release headers. The source
dictionary and received CSV use five different header spellings, explicitly
mapped below. These are documentation aliases for this exact release, not
automatic aliases for future datasets.

The [protocol][source-1] fixes a new literal review of 17 clinical/narrative
fields. The other fields retain their original source values and the previously
completed all-field source/care audit. Demographic and detailed reported-site
values are not newly normalised. All blank, unresolved, negative and uncertain
values remain distinct. No field establishes a unique person, event, confirmed
Irukandji diagnosis, causal treatment effect or complete care pathway.

Source definitions: [expanded supplied metadata][source-2]. Prior relational
evidence: [accepted source-care results][source-3].

| Actual CSV header | Supplied dictionary name | Permitted interpretation | Does not establish | New literal review |
| --- | --- | --- | --- | --- |
| CSIRO_ID | CSIRO_ID | Source release row key | Unique person, clinical event or independent report | false |
| EVENT_TYPE | EVENT_TYPE | Literal source class; this audit selects exact sting | Confirmed syndrome or verified species | false |
| STATE | STATE | Source state | Care location, domicile or reporting origin | false |
| REGION | REGION | Source geographic region | Clinical catchment or exposure denominator | false |
| LOCAL_GOV_AREA | LOCAL_GOV_AREA | Source local government area | Verified residence or unique event | false |
| MAIN_LOCALITY | MAIN_LOCALITY | Source locality label | Exact position, care site or person identity | false |
| SITE_INFO | SITE_INFO | Verbatim reported site details | Independent identity or clinical chronology | false |
| YEAR | YEAR | Source event-year value with associated precision fields | An exact complete event date | false |
| MONTH | MONTH | Source event-month value with range/precision context | An exact date from a placeholder or imputed month | false |
| DAY | DAY | Source day value with range/precision context | An exact day without checking DATE_RANGE and EXACT_DATE | false |
| DATE_RANGE | DATE_RANGE | Source possible date interval or description | A point date or multiple distinct events | false |
| TIME | EVENT_TIME | Source time literal; preserve precision and unknown coding | Onset, presentation or first reporting time | false |
| EXACT_DATE | EXACT_DATE | Source exactness flag; interpret with date range | Flag absence means a verified exact date | false |
| EXACT_TIME | EXACT_TIME | Source exactness flag; preserve unknown coding | Flag absence means a verified exact time | false |
| TIME_REPORTED | TIME_REPORTED | Reported timing description in source dictionary | Timestamp of first notification based on header alone | false |
| EVENT_RECORDED | EVENT_RECORDED | Reported date or period description | First-ever report or clinical record creation time | false |
| EVENT_COMMENTS | EVENT_COMMENTS | Review literal clinical statements, groups, citations and uncertainty separately | Every copied comment describes the particular individual row | true |
| LAT | LAT | Supplied latitude with stated accuracy | Independent exposure location validation | false |
| LON | LON | Supplied longitude with stated accuracy | Independent exposure location validation | false |
| LOCATION_ACCURACY | LOCATION_PRECISION | Supplied location accuracy category | Numerical error bounds without documented definition | false |
| EVENT_ONSHORE_OFFSHORE | EVENT_OFFSHORE_ONSHORE | Source onshore/offshore or environment category | Activity or confirmed exposure mechanism | false |
| LOCATION_COMMENTS | LOCATION_COMMENTS | Verbatim source location context; prior full-field review retained | A clinical symptom, unique person or care stage | false |
| WATER_DEPTH_M | WATER_DEPTH_M | Reported water depth, with source unit in field name | Depth for blank rows or causal dose | false |
| AGE | AGE | Supplied age literal and source context; no new normalization in this audit | Exact adult age, age at every event, or pediatric threshold without units | false |
| SEX | SEX | Literal supplied category; dictionary uses gender terminology | A validated sex/gender construct or an imputed missing category | false |
| HOME | HOME | Supplied home state/country context | Complete residence or ethnicity | false |
| HOSPITAL | HOSPITAL | Named or described care facility; reuse reviewed care assertions | First care, first reporter, ordered transfer or verified admission | false |
| RETRIEVAL | RETRIEVAL | Reported transport wording; reuse reviewed care assertions | Completed retrieval, first care or entire sequence from nonblank alone | false |
| STING_SITE_REPORTED | STING_SITE_REPORTED | Verbatim reported body site; preserve alongside standardised field | Exact anatomy beyond literal text or independently confirmed lesion | false |
| STING_SITE_BODY | STING_SITE_BODY | Source standardised body-area label | Independent anatomical confirmation or single sting | true |
| NUMBER_STINGS | NUMBER_STINGS | Source count literal; numeric/range/uncertainty retained unparsed | Exact exposure dose or number of unique cases | true |
| VISIBLE_STING | VISIBLE_STING | Explicit marks, their description and denial where stated | No mark because the field is blank | true |
| PPE_WORN | PPE_WORN | Reported protective-equipment wording and uncertainty | Protection efficacy or absent PPE from a blank | true |
| PATIENT_COMMENTS | PATIENT_COMMENTS | Cell-text-only clinical statements and qualifiers with exact spans | Current patient truth from a copied/group or historical statement | true |
| TIME_TO_ONSET | TIME_TO_ONSET | Source delay wording, units, range and anchor only when explicit | Minutes or an onset delay from every populated value | true |
| PATIENT_CONDITION | PATIENT_CONDITION | Literal condition/symptom domains and explicit qualifiers | A diagnosis or validated severity scale | true |
| BLOOD_PRESSURE | BLOOD_PRESSUREL | Exact readings or interpretation, measurement status and context | Units, normality, systolic/diastolic pairing, measurement time or hypertension threshold | true |
| NAUSEA_VOMITING | NAUSEA | Separate nausea and vomiting polarity when source permits | Both symptoms from any nonblank or combined yes label | true |
| PAIN | PAIN | Explicit pain/site/intensity wording | No pain in blank rows or inferred severity from treatment | true |
| SWEATING | SWEATING | Explicit sweating/locality/denial/uncertainty wording | Sweating from appearance or unrelated temperature text | true |
| TREATMENT | TREATMENT | Separate administration, bare mention, recommendation, response and care-only text | Receipt or efficacy from any nonblank drug/facility mention | true |
| DISCHARGED | DISCHARGED | Reported discharge or disposition literal; timing anchor may be unresolved | Complete recovery, discharge alive or a length of stay without evidence | true |
| ONGOING_SYMPTOMS | ONGOING_SYMPTOMS | Persistent/resolved symptom wording with explicit time context | Systematic follow-up or no sequelae when blank | true |
| NEMATO_SAMPLES | NEMATO_SAMPLES | Sample collection/testing/result wording with separate uncertainty | A confirmed culprit species or negative test when not taken | true |
| SPECIES_NAME | SPECIES_NAME | Supplied taxon attribution, independent of syndrome classification | Confirmed organism, laboratory identification or Irukandji diagnosis | true |
| PATROL | PATROL | Beach patrol characteristic as supplied | A reporting agent, actual contact or treatment provider | false |
| CURATOR | CURATOR | Supplied data-source/curation attribution | First reporter, treating clinician or firsthand observation | false |
| DATA_CODE | DATA_CODE | Source access code; preserve governing notice | New disclosure permission or semantic clinical evidence | false |
| PUBLIC_REFERENCE | PUBLIC_REFERENCE | Supplied report/citation identity with original overlap ledger | Retrieved/verified original report, unique patient or first report | false |
| ENTERED_BY | ENTERED_BY | Data-entry attribution | Clinical observer or first reporter | false |
| ENTERED_DATE | ENTERED_DATE | Source data-entry date | Event date, first report or time of care | false |

## Retention rules

Preserve exact source text and code points privately. A review unit groups
identical field/value literals only; repeated values do not identify common
patients. Every occurrence remains linked to its source row, while its person,
event and report-specific context remains unreviewed by this literal inventory.
Use the existing source-care ledger separately for source grain and explicit
relationships.

Each accepted clinical fact retains domain, polarity, cell-text scope, subject
and temporality, exact Unicode start/end offsets, evidence and rationale.
Numerical fragments remain unparsed where units or anchors are absent; values
that happen to occupy a clinical column may instead describe another domain.
Treatment mention and administration are separate source interpretations.

The clinical guide and coded literals are a research documentation resource.
They are not a case definition, a treatment protocol, a validated clinical
decision aid or independent human reference.

[source-1]: protocol.json
[source-2]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/qualification/venomics-curation-2026-12-11/v01/expanded-accompanying-metadata.txt
[source-3]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/analyses/venomics-clinical-completion-2026-12-13/source-care-results.md
