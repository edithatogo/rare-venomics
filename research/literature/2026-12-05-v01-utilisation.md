# V01 — Hospital utilisation and cost-of-illness feasibility

**Checked:** 5 December 2026 (Australia/Brisbane). **Scope:** bounded
published-aggregate source review, preliminary N0 continuation under V01.01/04;
not a systematic review, new clinical analysis, economic estimate or N1 freeze.
The earlier [bibliographic ledger](2026-11-26-v01-reconciliation.json) remains
authoritative for its original observations. See
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30#issuecomment-7429348836).
T06 is deferred at its existing acceptance boundary.

## Search receipt

PubMed connector, relevance sort, max 50 results, no date restriction; repeated
queries returned the following bibliographic IDs. The first query reported 17
hits but hydrated 16 with no next offset; coverage is therefore incomplete.
Results include unrelated papers, reviews and studies already in the ledger. No
assertion of exhaustive literature coverage.

1. Query (literal): `Irukandji[Title/Abstract] AND (hospital*[Title/Abstract] OR
   admission[Title/Abstract] OR length of stay[Title/Abstract] OR intensive
   care[Title/Abstract] OR economic*[Title/Abstract] OR cost*[Title/Abstract] OR
   retrieval[Title/Abstract])`

   Reported / returned: 17 / 16

   Returned PMIDs: 35925949, 27770113, 32604451, 37272501, 21878023, 23508658,
   15588216, 10615756, 28711467, 35638940, 12492390, 24182899, 23258458,
   19409658, 11837877, 23039299

2. Query (literal): `Irukandji[Title/Abstract] AND (review[Publication Type] OR
   epidemiology[Title/Abstract] OR burden[Title/Abstract])`

   Reported / returned: 19 / 19

   Returned PMIDs: 24275176, 34040609, 27770113, 37272501, 22361384, 23508658,
   16451431, 21824077, 9613803, 10688264, 27748058, 24318773, 23258458,
   26598636, 16928389, 2888220, 19135019, 12492389, 25694497

3. Query (literal): `Irukandji[Title/Abstract] AND (cost of
   illness[Title/Abstract] OR economic evaluation[Title/Abstract] OR cost
   effectiveness[Title/Abstract] OR health economics[Title/Abstract] OR medical
   costs[Title/Abstract])`

   Reported / returned: 1 / 1

   Returned PMIDs: 35925949

Supplementary targeted web searches covered original MJA hospital studies,
Irukandji hospital length of stay, historical retrieval costs, economic burden,
Fenner 1999, Rowley 2022, and the AIHW official report. Read publisher
HTML/abstracts and a text rendering of the 2012 review; primary historical
cost-letter text and its costing inputs were not obtained. No original datasets,
patient records, raw provider responses or full article copies retained.

## Published utilisation evidence (source-specific; not pooled)

1. Report: [Little & Mulcahy 1998, PMID
   9887916](https://www.mja.com.au/journal/1998/169/11/years-experience-irukandji-envenomation-far-north-queensland),
   methods/results

   Setting and denominator: Two Cairns EDs, 1996, 62 people

   Reported utilisation: 60 discharged within 24.5 h; two needed high-dependence
   care

   Qualification: Authors explicitly state 30 cases appeared in an earlier
   report; same site/time window may overlap PMID 23508658. No overall admitted
   proportion inferred.

2. Report: [Huynh et al. 2003, PMID
   12492390](https://www.mja.com.au/journal/2003/178/1/severity-irukandji-syndrome-and-nematocyst-identification-skin-scrapings),
   hospital admissions subsection

   Setting and denominator: Cairns, 2001–02, 116 syndrome cases within 128
   marine presentations

   Reported utilisation: ED discharge 42; observation ward 54; CCU 8;
   general/paediatric ward 11; interhospital ICU transfer 1. Reported admission
   mean 1.6 days, maximum 5 days.

   Qualification: Disposition categories sum to 116. Do not equate observation
   with admitted episodes or multiply the mean by all cases. Mean's precise
   denominator requires verification; subsequent facility stays not measured
   here. Potential overlap with longer Cairns series.

3. Report: [Macrokanis et al. 2004, PMID
   15588216](https://www.mja.com.au/journal/2004/181/11/irukandji-syndrome-northern-western-australia-emerging-health-problem),
   results

   Setting and denominator: Broome, Jan 2001–July 2003, 88 syndrome cases from
   111 marine-sting presentations

   Reported utilisation: 15 admissions (17% as reported); median stay 1 day; one
   interhospital evacuation

   Qualification: Retrospective chart analysis of prospectively identified
   presentations; different eligibility and facility context. No independent
   person-level crosswalk.

4. Report: [Nickson et al. 2009, PMID
   19409658](https://pubmed.ncbi.nlm.nih.gov/19409658/), abstract

   Setting and denominator: Northern Territory, 1990–2007, 87 people

   Reported utilisation: 49% admitted; 16% aeromedical retrieval

   Qualification: Mixed prospective/retrospective ascertainment. Percentages
   retained as published; do not infer exact counts or pool with Broome.

5. Report: [Isman et al. 2022, PMID
   35638940](https://doi.org/10.1111/1742-6723.14017), abstract

   Setting and denominator: 114 combined Cairns cases, 2016–20 plus older trial
   participants

   Reported utilisation: Treatment resource measure (opioid consumption); length
   of stay and complete facility episode costs not established from inspected
   abstract

   Qualification: Explicit trial reuse; exact subset and independent
   contemporary denominator unknown. No causal treatment or cost-saving estimate
   inferred.

6. Report: [AIHW 2024 report, Figure
   16](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-animals/wildlife-and-venomous-animals)

   Setting and denominator: Australia, 2021–22, admitted injury hospitalisations

   Reported utilisation: 121 jellyfish hospitalisations, including 91 Irukandji

   Qualification: Source-reported coded episodes, not unique patients or all ED
   contacts. Published HTML corroborates prior manual figures; no workbook
   bytes, transfer deduplication, HHS-specific counts or direct costs.

## Economic claim provenance

Do not treat repeated statements as independently measured costs. Retain
geography, perspective, resource types, time horizon, currency/price year and
whether a figure is a measured observation, extrapolation or contextual
assertion.

1. Source: [Fenner 1999, PMID
   10376041](https://pubmed.ncbi.nlm.nih.gov/10376041/)

   Reported amount / construct: Historical letter, cited in Carrette et al. 2012
   as the basis for annual direct retrieval/treatment estimates

   Disposition: Exact bibliographic identity verified; original cost table/text
   not retrieved. Distinguish [Fenner & Carney 1999, PMID
   10615756](https://pubmed.ncbi.nlm.nih.gov/10615756/), whose abstract also
   mentions economic costs.

2. Source: [Carrette et al. 2012, PMID
   23258458](https://pubmed.ncbi.nlm.nih.gov/23258458/)

   Reported amount / construct: Historical northern Australian annual
   direct-care/retrieval estimate AUD 1–3 million, cited to ref. 27 (Fenner
   letter)

   Disposition: Secondary estimate in review's cost section (HTML text rendering
   at
   <https://paperzz.com/doc/9296633/review-article---diving-and-hyperbaric-medicine-journal>);
   no contemporary cost inputs or primary table verification.

3. Source: [Rowley et al. 2022, DOI
   10.1371/journal.pone.0272359](https://doi.org/10.1371/journal.pone.0272359)

   Reported amount / construct: Abstract: AUD 3 billion annual combined
   medical/tourism burden. Introduction: AUD 1–3 million in annual direct
   treatment cost, citing Gershwin et al. 2014, DOI 10.1098/rsif.2013.1168.

   Disposition: Distinct constructs within the same ecology article; not a new
   economic analysis. Primary cost calculation, price year and the aggregate
   tourism component not verified. Do not use either amount as current hospital
   cost.

4. Source: [JCU research news, 17 August
   2023](https://www.jcu.edu.au/AITHM/news-and-media/stories/aithm-research-stories/world-first-research-into-the-ebb-and-flow-of-the-deadly-irukandji-jellyfish)

   Reported amount / construct: AUD 15–20 million annual medical-care estimate
   and a separate tourism-loss assertion

   Disposition: Institutional news, not independent cost-of-illness measurement;
   source calculation and scope unresolved. Not inflation-adjusted or pooled.

A bounded search found older cost discussion and repeated estimates, not a
verified contemporary Irukandji-specific episode-cost dataset. This is an
evidence gap in the inspected sources, not proof of global novelty.

## Next research decision

**N0 continuation: narrow / feasibility.** Prioritise a hospital-perspective
cost-of-illness and resource-use evidence review under V01, not a new molecular
or model track. Candidate contribution is separating ED, observation, inpatient,
critical care and retrieval utilisation, checking episode definitions, and
determining what can be estimated with modern cost data. Do not combine
heterogeneous admission proportions or multiply national episodes by historical
or mixed-perspective amounts. Published clinical studies and AIHW figures are
comparison points, not independently linked observations.

Next source targets: original historical cost report/letter, current official
AIHW supplementary tables and eligible published aggregate hospital/retrieval
cost data. For a future HHS study, predeclare episode and transfer boundaries,
contemporaneous costing perspective and unit-cost source, price year, costs
included/excluded, uncertainty and handling of missing clinical/resource data. A
hospital-perspective total or cost-effectiveness estimate needs actual
compatible inputs; additional approved records, if needed, require their
separate governance route. No claims about individual HHS bed-days, patient
counts, causal treatment effects, intervention savings or societal costs from
this receipt. No data transfer, new dependency, clinical model, institutional
determination, N1 freeze or scientific milestone closure.

Ponytail: extend the existing study-level ledger and plan with this dated
evidence, preserve earlier receipts and do not add an extraction engine or
economic simulation before actual eligible cost observations. Check prior art,
journal scope and applicability immediately before any later N1; assess whether
a methodological review or empirical economic study can make a distinct
contribution.

## Contemporary Australian costing sources and access — 5 December continuation

Source qualification only. Existing V01.01/04 scope and earlier search receipt
are retained. No new clinical data, workbook bytes, cost estimate or scientific
freeze.

1. Official source: [AIHW Injury in Australia: Contact with people, plants and
   animals](https://www.aihw.gov.au/reports/injury/contact-with-living-things),
   2024–25; [data
   page](https://www.aihw.gov.au/reports/injury/injury-in-australia/data)

   Observed capability and disposition: Supplementary Table H16 is the relevant
   cause-specific activity target. Headline ranking excludes causes with at most
   100 hospitalisations; absence is not zero. The broader category's severity
   measures are not Irukandji measures. Retrieved data-page text did not expose
   an XLSX link; current syndrome-specific count and workbook unverified.
   Preserve 2016–17/2017–18 series break.

2. Official source: [AIHW Contact with animals technical
   notes](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/technical-notes),
   Table 17

   Observed capability and disposition: Published classification identifies
   X26.01 as Irukandji within X26.0 jellyfish. Confirm coding edition and
   completeness by year. An external-cause code is not a DRG or independently
   validated syndrome diagnosis.

3. Official source: [AIHW disease expenditure database
   2024–25](https://www.aihw.gov.au/reports/health-welfare-expenditure/health-system-spending-disease-injury-2024-25/data)

   Observed capability and disposition: Machine-readable 2013–14 to 2024–25
   estimates by condition, spending area, jurisdiction and current/constant
   prices, including cost per service. [Latest
   edition](https://www.aihw.gov.au/reports/health-welfare-expenditure/health-system-spending-disease-injury-2024-25/report-editions)
   supersedes earlier estimates. Broader comparator only until actual condition
   mapping establishes syndrome-level resolution; no workbook inspected.

4. Official source: [IHACPA NHCDC public sector
   2023–24](https://www.ihacpa.gov.au/resources/national-hospital-cost-data-collection-public-sector-2023-24)

   Observed capability and disposition: Released 1 June 2026. Public
   cost/activity benchmark with jurisdictional quality statements; [appendix
   XLSM](https://www.ihacpa.gov.au/sites/default/files/2026-05/nhcdc_public_appendix_tables_2023-24.xlsm)
   directly linked. Browser binary retrieval unavailable; development-container
   download failed DNS resolution. No bytes, workbook schema or checksum. Do not
   execute macros. [2024–25
   specification](https://www.ihacpa.gov.au/resources/national-hospital-cost-data-collection-nhcdc-public-sector-2024-25)
   is a submission template, not published results.

5. Official source: [National Efficient Price
   2026–27](https://www.ihacpa.gov.au/resources/national-efficient-price-determination-2026-27)

   Observed capability and disposition: AUD 7,418 per NWAU, admitted acute
   AR-DRG v12.0. Funding comparator, not incurred treatment cost. Do not assign
   a DRG or weight to an external-cause code by assumption.

6. Official source: [Queensland
   QHAPDC](https://www.health.qld.gov.au/dsb/collections/qhapdc), [EDC/common
   items](https://www.health.qld.gov.au/dsb/crdi), [DSB access
   route](https://www.health.qld.gov.au/dsb/how-to-access-data-from-dsb)

   Observed capability and disposition: Governed state activity collections:
   admitted separation, facility, care type, length of stay, transfer, DRG and
   available ICU fields; ED arrival, triage, timing and disposition. Actual
   field and linkage availability must be confirmed. ED diagnoses are not
   equivalent to admitted external-cause coding.

7. Official source: [Queensland NHCDC data item
   specification](https://www.health.qld.gov.au/__data/assets/pdf_file/0032/834188/crdi-nhcdc.pdf)

   Observed capability and disposition: Public-hospital summary costs from
   2009–10 onwards, varying facility coverage: year, facility,
   direct/overhead/total actual costs matched to QHAPDC, EDC or QHNAPDC events.
   Detailed cost buckets may be available on justified application. PDF text
   observed; page-image retrieval failed. Custodian on current CRDI page:
   Healthcare Purchasing and Funding Branch. Not all facilities have event-level
   costs; approvals and matching required. No application lodged.

8. Official source: [IHACPA research
   access](https://www.ihacpa.gov.au/health-care/data/data-access-and-release-researchers)

   Observed capability and disposition: Governed national cost and activity
   research route; generally requires ethics evidence, jurisdiction review,
   secure SDMS analysis and approved output release. Provider states at least
   4–6 months for access if approved and approximately 8–12 weeks for output
   approval, not a project commitment. No application.

9. Official source: [QAS custodian
   listing](https://www.health.qld.gov.au/dsb/crdi)

   Observed capability and disposition: Separate clinical/dispatch data approval
   process. Retrieval activity and costs require separate source confirmation;
   not all aeromedical costs are necessarily in hospital or QAS records.

### Minimal aggregate feasibility extract (draft, not submitted)

Prefer actual allocated acute-care costs to national DRG averages. Request
confirmation of latest common complete cost year and costed coverage; 2023–24 is
a practical candidate common year for public benchmarking, not a fixed analysis
period. Select a common complete interval before N1. Do not multiply the 2021–22
national admission count by later average hospital costs.

- In the approved local/state environment, seek disclosure-reviewed aggregate
  counts of eligible ED presentations, admitted separations, costed and uncosted
  activity, and linked acute-care spells where available. Validate a
  clinical/coding case definition with coding staff, including non-admitted
  cases. Do not label all jellyfish presentations Irukandji.
- Measure acute-care allocated total and mean cost per complete eligible care
  spell only where linkage and episode boundaries are established; otherwise
  report ED and admitted episode cost separately. Request aggregate bed-days, ED
  duration, observation disposition, critical-care use and transfers with
  denominators and availability. Prevent double counting ED costs included in
  admitted cost; missing costs are not zero.
- Reconcile direct plus overhead to total; preserve period, cost coverage,
  scope, uncertainty and price basis. Use an agreed price-year adjustment only
  with a documented compatible deflator. Keep transport/retrieval separate until
  its inclusion and overlap are verified. For eligible Queensland activity use
  observed QWAU and the applicable QEP/model phase or the source-calculated
  GENWAU dollar amount. Retain NWAU as a separate national comparator, not
  Queensland funding. Keep funding distinct from allocated cost, marginal cost
  and cash savings.
- Start with aggregate tables and metadata under custodian-set disclosure
  controls; no patient records, identifying combinations, local confidential
  costs or clinical text in Git/HF. Any subsequent event-level study requires
  the applicable institutional, ethics, source, method and execution acceptance.

N0 continuation: **narrow / feasibility**. Public sources support activity and
benchmarking context; no verified contemporary syndrome-specific total cost is
established. The existing plan already links this receipt. Reuse existing cost
and activity systems rather than adding an estimator, model, database or
pipeline. T06 remains deferred and all parent scientific gates remain open.

## Report-level numerical benchmark and activity-definition correction

5 December continuation.

Actual primary-report tables were inspected in the browser (not downloaded
workbook payloads). This is a source-transcription and arithmetic QC increment,
not a disease-specific estimate or N1 analysis.

Source: IHACPA, [NHCDC Public Sector Report 2023–24, June
2026](https://www.ihacpa.gov.au/sites/default/files/2026-05/nhcdc_public_sector_report_2023-24.pdf),
CC BY 4.0 subject to stated exclusions. Read extracted text and actual rendered
pp. 12, 16, 17, 29, 30, 31 (page indices 11,15,16,28,29,30). Table 9 (p. 17),
Table 19 (p. 29), nominal reported AUD and in-scope activity.

1. Financial year: 2021–22

   Acute separations: 6224642

   Acute total cost (AUD): 36146820513

   Acute mean: 5807

   Same-day mean: 1611

   Overnight mean: 11926

   ED presentations: 8270175

   ED total cost (AUD): 7364697013

   ED mean: 891

2. Financial year: 2022–23

   Acute separations: 6506233

   Acute total cost (AUD): 40586906814

   Acute mean: 6238

   Same-day mean: 1744

   Overnight mean: 12825

   ED presentations: 8574940

   ED total cost (AUD): 8400444207

   ED mean: 980

3. Financial year: 2023–24

   Acute separations: 6964697

   Acute total cost (AUD): 44681494799

   Acute mean: 6415

   Same-day mean: 1840

   Overnight mean: 13126

   ED presentations: 9056784

   ED total cost (AUD): 9557416686

   ED mean: 1055

Six independent arithmetic checks: each total divided by the matching stream
count, rounded to the nearest dollar, reproduces the published overall mean
(6/6). Same-day and overnight denominators were not obtained; those means are
reported, not independently recomputed. The national casemix is not a proxy for
Irukandji. No inflation adjustment or additive episode-cost assumption. Report
preparation used AR-DRG v11.0 and AECC v1.2 (pp. 16, 29); do not substitute the
current pricing classification. Table 9's admitted GWAU average cost differs
from Table 6 for 2023–24; exclude that metric from this benchmark pending
clarification.

Queensland, 2023–24 (Tables 10 and 20, pp. 17 and 30):

1. Stream: Admitted acute

   In-scope NHCDC records: 1719193

   In-scope ABF activity: 1744346

   Reported costed activity: 99%

   Recomputed percentage: 98.56%

2. Stream: ED

   In-scope NHCDC records: 2345430

   In-scope ABF activity: 2429414

   Reported costed activity: 97%

   Recomputed percentage: 96.54%

Both ratios reproduce the published whole-percent figures (2/2). Queensland mean
ED cost is AUD 946 (p. 31 text and Figure 18). This is jurisdiction-wide, not
Irukandji-specific or individual-HHS coverage or cost. The landing page lists
the appendix XLSM; following its ordinary download link through the browser
returned inaccessible binary, and a direct development-container HEAD attempt
failed DNS resolution (curl exit 6). No actual workbook bytes, PDF download hash
or syndrome-level cost rows obtained. Do not execute macros.

### AIHW count definition and historical anchor

The earlier description of the 2021–22 counts as coded episodes with transfer
deduplication unverified is superseded at report-definition level. The official
[2024 Contact with animals technical
notes](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/technical-notes),
sections Injury case identification, Estimating index cases and Table 17,
specify principal injury diagnosis, nominal external cause and exclusions of
transfers from another hospital and specified repeat-care records to approximate
incident counts. The report's 91 Irukandji-coded cases within 121 jellyfish
cases are **estimated index injury hospitalisations**, not raw separations,
unique people or complete linked care spells. They cannot be multiplied by a
mean cost per separation as if units matched. Confirmed from [Figure
16](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-animals/wildlife-and-venomous-animals).
ICD-10-AM 11th edition applies to 2021–22.

Additional primary-report anchor: AIHW and Flinders University, Pointer S
(2021), [Venomous bites and stings,
2017–18](https://www.aihw.gov.au/getmedia/78b416bf-0250-4368-89d6-81e2d9f32528/aihw-injcat-215.pdf.aspx),
INJCAT 215, published March 2021, CC BY 3.0 AU subject to stated exclusions.
Table 13, printed p. 24: 41 Irukandji-coded hospitalised injuries among 73
jellyfish-related cases. Text extraction verified; p. 24 image retrieval failed,
p. 25 image was inspected and corroborates the denominator of 41. Methods p. 27
describe first relevant external cause in the X20–X29 range anywhere in the
record, principal injury diagnosis, exclusion of interhospital transfer
admissions and rehabilitation procedures. 2017–18 uses the 10th edition, and the
nominal-cause selection and exclusion rules differ from the later report. This
anchor is not a validated comparable time series or evidence of an incidence
trend. Do not recover suppressed cells from other totals.

The [latest injury report technical
notes](https://www.aihw.gov.au/reports/injury/injury-in-australia/contents/technical-notes/injury-hospitalisations)
(updated 27 November 2026) retain index-case estimation and document ICD-10-AM
12th edition for 2022–23 through 2024–25. The later H16 cause series and coding
appendix workbook still need actual access and definition reconciliation. No
current syndrome-specific count inferred from absence in headline figures.

**Decision:** public aggregate contextual benchmark is populated and checked at
report level. Eight arithmetic checks passed; no new software/tests or clinical
inference. Keep the underlying workbook and syndrome-specific cost study held.
For any later approved aggregate request, explicitly distinguish (a) estimated
index incidents for epidemiology, (b) costed separations/presentations for
costing and (c) complete linked care spells where available. Preserve the
previous receipts, no data or release mutation, and no new infrastructure.

## Queensland QWAU and GENWAU funding-source qualification

Owner clarification: use Queensland's IHACPA-derived ABF model rather than an
independently reconstructed reimbursement model. The official unit is Queensland
Weighted Activity Unit (QWAU). Keep the national and state calculations
separately identified. Per owner direction, restrict funding sources to
statewide Queensland Health policy, applicable statewide QEP/model-phase
specifications and IHACPA national weights; exclude all individual HHS service
agreements, deeds, activity allocations and locally negotiated prices. A
statewide phase and price are not yet verified for every study year.

- [Queensland Health funding
  models](https://www.health.qld.gov.au/system-governance/health-system/managing/funding-model),
  updated 24 July 2026: the state model follows the national approach with local
  modifications; block-funded and other services remain distinct. [NHFB
  Queensland 2025–26 payment
  basis](https://www.publichospitalfunding.gov.au/public-hospital-funding/pay/basis-national-health-reform-payments-states-and-territories/queensland-basis-national-health-reform-payments-2025-26)
  confirms IHACPA NEP25 and weights underpin ABF, with supplementation where
  applicable. Neither establishes identical numerical state and national weights
  for every episode.
- [HHS Funding and Purchasing Guidelines 2023–24
  v1.0](https://www.publications.qld.gov.au/ckan-publications-attachments-prod/resources/c8b19f98-6a34-4db7-a660-1e60391e4325/hhs-funding-and-purchasing-guidelines-2023-24-v1.0.pdf),
  December 2023, section 3.3, printed p. 8: national price weights are adapted
  locally; GEN_WAU derives both measures. Text inspected; page rendering
  unavailable. Do not carry historic localisations forward without checking
  their effective phase.
- [Casemix / GENWAU funding data
  items](https://www.health.qld.gov.au/__data/assets/pdf_file/0034/1149658/crdi-funding.pdf),
  p. 1, text and rendered page verified: approved funding data for admitted
  activity from 2010–11 and ED/non-admitted activity from 2016–17. The
  documented calculation uses QWAU times the applicable year's QEP; model phase
  identifies the applicable weight and price version. The form lists financial
  year, facility and calculated funding amount. Request the underlying QWAU,
  price, phase, eligibility and any adjustments as supplementary fields if the
  custodian can provide them; their availability is not established by the form.
  Custodian determines linkage keys and approval. Separate from NHCDC incurred
  cost.

### Revised minimum costing and funding extract (draft)

Use the existing approved casemix/costing environment and the same clinically
validated cohort. Prefer a disclosure-reviewed aggregate table by financial
year, ABF eligibility, care stream and approved geography, with counts for
availability and match quality. Do not place event identifiers or confidential
records in Git/HF.

1. Quantity: Hospital utilisation

   Definition and acceptance: Actual ED presentations, admitted separations,
   bed-days and linked spells only where supported; use the source-specific
   denominator.

2. Quantity: State-weighted activity

   Definition and acceptance: Sum of observed QWAU within a documented common
   model phase and care stream; report coverage and phase. Do not pool unlike
   phases without an evidenced common revaluation.

3. Quantity: Modelled state ABF value

   Definition and acceptance: Sum of source GENWAU funding dollars for eligible
   activity. If independently reconciling, use each applicable QWAU × QEP, with
   documented phase and any included adjustments. Preserve source amount and
   investigate discrepancies rather than assume all values are simple unadjusted
   weights.

4. Quantity: Allocated hospital cost

   Definition and acceptance: Matched actual NHCDC total cost (with
   direct/overhead components), consistent episode boundaries and scope; no
   double counting.

5. Quantity: Modelled funding–cost difference

   Definition and acceptance: GENWAU value minus matched NHCDC cost only for the
   same ABF-eligible activity and accounting scope, with missingness, coverage
   and period recorded. Report absolute and per-episode means only on a
   compatible matched denominator. This is not a realised operating margin,
   incremental revenue, or cash saving.

6. Quantity: National comparator

   Definition and acceptance: Optional observed NWAU and applicable NEP,
   separately labelled; not substituted for QWAU/QEP.

Keep block-funded care in the cost and utilisation analysis where observable,
but do not invent episode-level ABF payments for it. Report retrieval separately
until linkage and cost boundaries are established. No new model, software or
reimplementation of GENWAU. No access request submitted, no Queensland
patient/cost/funding records acquired, no current statewide model phase or QEP
verified and no syndrome-specific funding or cost estimate calculated. Existing
governance and N1 requirements remain in force.

## Statewide July 2026 funding guidance and ED surveillance sources

5 December follow-up.

The preceding bounded source review is accepted at its original [archived
revision](../../conductor/archive/v01_utilisation_20261205/index.md). This
follow-up is source qualification only, not a new N1, incidence estimate, or
economic analysis.

### Current general statewide funding guidance

Queensland Health's [Hospital and Health Services Funding and Purchasing
Guidelines — General
Guidelines](https://www.publications.qld.gov.au/dataset/e1c2648f-eb8e-4e7f-a0d7-42604cd9212f/resource/c8b19f98-6a34-4db7-a660-1e60391e4325/download/hhs-funding-and-purchasing-guidelines.pdf),
July 2026, 25 pages, catalogue updated 27 July 2026, CC BY 4.0 subject to stated
conditions. Text extracted from the primary PDF; screenshots of printed pp. 2,
11 and 12 could not be retrieved. No original PDF bytes/checksum retained. This
is a statewide general guideline, not an individual HHS agreement or deed.

Sections 3.2.1–3.3.2 (pp. 10–11) confirm national classifications and pricing
weights, Queensland-specific localisations, GEN_WAU derivation of both activity
units, and QEP determined by the purchasing pool and recurrent activity. Section
3.4 (p. 12) distinguishes block funding. Appendix B (p. 21) directs users to
QHEPS Funding Models for financial-year classification and weight versions and
identifies <HPFB@health.qld.gov.au> as an alternative request route for readers
without access. Detailed QEP and localisations are referenced in the purchasing
model specifications, not enumerated here. Consequently use this edition as
current general guidance; retain older dated evidence for historic years. No
current numerical statewide QEP, full model-phase series or weights obtained, no
access to QHEPS, and no enquiry sent. Retain actual GENWAU dollar amounts and
observed applicable state weights in the matched cohort specification; do not
infer state prices from national NEP or facility agreements.

### Emergency department ascertainment and source overlap

1. Source (published report / public metadata): [AIHW Injury in Australia: data
   sources](https://www.aihw.gov.au/reports/injury/injury-in-australia/contents/technical-notes/data-sources),
   updated 27 November 2026

   Observation: National ED injury data lack standardised external-cause
   information; the report does not analyse the relevant free-text fields.

   Qualification / disposition: National admitted injury code and ED diagnosis
   are different ascertainment systems. No national Irukandji ED count inferred.

2. Source (published report / public metadata): [AIHW principal diagnosis data
   cubes](https://www.aihw.gov.au/reports/hospitals/principal-diagnosis-data-cubes/contents/technical-notes),
   updated 5 August 2026; [cube
   listings](https://www.aihw.gov.au/getmedia/13a16c08-194d-4df6-b3c2-4f672de453a6/principal-diagnosis-data-cubes.pdf?inline=true&v=20250714095204)

   Observation: Separation-level principal-diagnosis aggregates, available by
   ICD-10-AM edition and year through 2024–25.

   Qualification / disposition: Principal diagnosis is not the external-cause
   field. The cubes cannot establish X26.01 cohort membership, index incidents
   or a linked cost cohort. Suppression applies; never reconstruct suppressed
   values. No workbook bytes acquired.

3. Source (published report / public metadata): Queensland Injury Surveillance
   Unit (QISU), [Bulletin 64, Bites and
   Stings](https://metronorth.health.qld.gov.au/qisu/wp-content/uploads/sites/22/2020/09/bulletin-64.pdf),
   February 2001

   Observation: Participating EDs, 1998–2000; 3,708 bite/sting presentations,
   including eight described as Irukandji.

   Qualification / disposition: Reported labels, not confirmed syndrome
   diagnoses. Text inspected; page images unavailable. Earlier interval is
   nested in the later QISU bulletin and hospitals overlap; not an additional
   independent cohort.

4. Source (published report / public metadata): QISU, [Bulletin 95,
   Envenomation](https://metronorth.health.qld.gov.au/qisu/wp-content/uploads/sites/22/2020/09/bulletin-95.pdf),
   March 2007

   Observation: Participating EDs, Jan 1998–Dec 2005; 7,981 presentations, 301
   jellyfish presentations, 140 admitted (47% as reported), 34 attributed to
   Irukandji.

   Qualification / disposition: Actual Table 3 image on page index 2 and primary
   text checked; page images for methods and subtype narrative unavailable.
   Admission figure is for all jellyfish, not for the Irukandji subgroup. Case
   attribution is not an independently validated diagnosis. No patient-level
   data or cross-report linkage.

5. Source (published report / public metadata): [QISU data
   overview](https://metronorth.health.qld.gov.au/qisu/data), updated 29 July
   2026; [data request
   route](https://metronorth.health.qld.gov.au/qisu/data-request)

   Observation: Triage injury surveillance at participating EDs, including
   diagnosis, incident classification and admission status; changing
   participation, variable completion, clinical coder supplementation and lag.

   Qualification / disposition: Use only as a complementary ascertainment
   source. QISU itself cautions against general incidence/trend estimation;
   direct inpatient pathways and non-participating EDs can be missed. An
   authorised custodian-produced aggregate report could assess the available
   cohort. No report requested.

6. Source (published report / public metadata): [Queensland open data: QISU
   injury
   presentations](https://www.data.qld.gov.au/dataset/injury-presentations-from-queensland-injury-surveillance-unit),
   January 1999–December 2013, CC BY 3.0

   Observation: Listed XLSX of injury nature at participating EDs.

   Qualification / disposition: Resource page returned JavaScript verification;
   no bytes or field-level evidence. No bypass or assumption of a
   syndrome-specific field.

Report-level QC: 140 / 301 = 46.51%, which rounds to the bulletin's 47%. This is
a source consistency check, not a newly estimated disease-specific admission
probability. The 2007 bulletin's subtype narrative has internally inconsistent
counts for at least one subgroup measure; no corrected triage/clinical severity
values inferred or reused. Treat the earlier and later reports as possible
overlapping releases of the same surveillance source, not independent data;
exact membership is unknown. Do not add the eight earlier cases to the 34 later
attributed cases. Keep the administrative case definition, clinical validation
and source-specific units distinct.

**Decision:** retain the statewide cost-of-illness feasibility question with two
complementary ascertainment routes: admitted activity and governed ED
activity/validation, not a combined incidence denominator. The already-drafted
statewide aggregate specification in
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30#issuecomment-7430152128)
remains the minimum required; QISU is optional, not another mandatory dataset.
Current QEP details and actual matched costing remain external prerequisites. No
new code, clinical data, model, study results, external communication, dataset
publication, or scientific admission.

## 6 December — hosted public-document intake

PR #97 was received at `dfd4fbef920b3a00350444346751377f26586aa6`; [receiving
Strict CI
47474597947](https://github.com/edithatogo/rare-venomics/actions/runs/47474597947)
completed 34/34 full-scope checks, 180 harness tests, clean source tree, 219.944
s. Downloaded artifact 15913575985 (258,328 bytes, SHA-256
`72d0bb28a8fe8d64bd3405df7d3e94899c66341972e7273b42b1a97826154680`), digest/50
unique ZIP members/CRC/receipt and all logs verified. No new scientific or
device acceptance.

The owner's merged hosted-first policy (#96) permits this workload on free
standard hosted Linux. The existing [V01 public-source
workflow](../../.github/workflows/v01-public-source.yml) retains the accepted
PubMed job unchanged and adds a separate bounded read-only acquisition job for
three exact publicly listed documents: NHCDC 2023–24 appendix XLSM, July 2026
statewide general funding guidelines and the current AIHW Injury in Australia
report PDF. Ordinary requests only; no retries on refusal, credentials,
redirects, private HHS agreements, new package/runtime or macro/formula
execution. Existing workbook-structure tests and inspector reused from T01, with
no changes to the owning code. Retain hashes/structural receipt only, not
original source files. PDF link inventory can identify candidate public workbook
URLs, not prove table availability or authorise automatic downloads. QEP and
actual matched data remain unverified.

Local direct IHACPA connection on 6 December failed DNS (curl exit 6). Official
AIHW data pages still lack visible XLSX links in retrieved HTML; the June 2026
report's data listing (p. 66) confirms national H1–H24 up to 2024–25, a
machine-readable workbook and separate jurisdiction workbook, not confirmed
syndrome-level rows. Browser page-render requests for the data listing and
statewide guideline pp. 11–12 failed. This hosted candidate must produce actual
per-source status, byte size/hash and format evidence before any access
limitation can be marked resolved. No scientific analysis or new data release;
preserve all earlier refusals and the approved aggregate feasibility handoff.

### Actual first hosted attempt and single transport fallback

[V01 source run
47593037674](https://github.com/edithatogo/rare-venomics/actions/runs/47593037674),
document job 145903579677, merge candidate
`74403bfe76bf67dd94ca1658919747f52aa36519`: eight existing workbook structural
tests passed; document acquisition exited 2. Downloaded artifact 15962519588
(739 bytes; SHA-256
`736e36c4335846c83036c679fb87ea0a9b88fe10227c27bd4b47052a9ad0923e`), sole JSON
member and CRC verified. All three byte-verification flags false: NHCDC curl
exit 92/HTTP 000 (transport error); statewide general guideline curl exit 0/HTTP
202; AIHW curl exit 22/HTTP 403. No actual document bytes or table cells
verified.

Do not repeat provider refusal/challenge responses. Narrow this successor to a
single ordinary HTTP/1.1 transport fallback on the same exact public IHACPA URL,
no redirects, no credentials, no raw source export. Reuse the existing workbook
tests and structural reader without changing their code. Retain the prior
partial failure receipt. If the fallback also fails, stop automated acquisition
on this route and record the external source-access hold rather than extend the
downloader. No scientific or QEP acceptance.

### Final transport disposition — stop the failed acquisition route

The single permitted transport fallback completed on 6 December. [Run
47593228851](https://github.com/edithatogo/rare-venomics/actions/runs/47593228851),
exact tested merge candidate `2ab64514ba8510a4e8e93465adffef5ea2bc3d76`,
document job 145904210390: the NHCDC request timed out (curl exit 28, HTTP 000),
`bytes_verified=false`, status held. Artifact 15963119332, 658 bytes, SHA-256
`651c6cf9882a48e14af64a41687aa473c730d900257c71c00d18e3ea0ba256da`, downloaded;
actual single JSON member, CRC and provider digest verified. No source file or
workbook cells verified. Queensland HTTP 202 and AIHW HTTP 403 were not retried.
Original three-source failure artifact 15962519588 was re-read; the three
records remain held, with curl/HTTP outcomes 92/000, 0/202 and 22/403
respectively. Preserve the original and fallback run references and digests
above.

The unchanged bibliographic job on run 47593228851 succeeded: actual artifact
15964036155 (877 bytes, SHA-256
`f124906a903819f75057d923478816f6fb6b6b5bfb8427002d1adbd080e14195`) downloaded,
CRC/digest and sole receipt verified. All 12 requested PubMed IDs returned, HTTP
200, 21,087 source bytes with SHA-256
`1f6cb3edc23afcb30aa3080c929dcec569ace3599362b8510d8d4528c96ef1b8`, matching the
prior accepted source replay. No actual clinical records retrieved.

**Ponytail disposition:** remove the unsuccessful document-retrieval job from
the PR candidate; restore the existing public-source workflow exactly to its
base contents. Receive the observed failure and bibliographic evidence as
documentation only. Retain historical commits/runs; do not mark the workbook
acquisition or analytical eligibility complete. No repeated requests, alternate
access-control routes, new download workflow, or further parser work. Continue
through ordinary authorised source/custodian routes when an eligible file is
available.

## 6 December — V01.02 independent publication and outcome provenance

After the source-access hold, prioritise report-level clinical evidence
reconciliation, not patient-level linkage or another model. This is a bounded
source review, no treatment recommendation, N1 freeze, comparative-effect
estimate or economic result.

1. Source: [McCullagh et al. 2012, PMID
   23039299](https://doi.org/10.1111/j.1742-6723.2012.01602.x)

   Verified observation and implication: Publisher abstract identifies a
   single-site randomised trial, November 2003–May 2007, 39 enrolled;
   resource-use outcome was length of stay. Authors report no statistically
   significant between-group difference in length of stay; this is not evidence
   of equivalence or an established cost effect. The JCU repository's full text
   is restricted. A search-indexed PDF text extract (TAPNA) describes 121
   eligible-era ED presentations before trial exclusions, but direct document
   access led to login and page-image retrieval failed. Do not use that number
   as an admitted denominator or infer arm-specific length-of-stay estimates
   from inaccessible tables.

2. Source: [Isman et al. 2022, PMID
   35638940](https://doi.org/10.1111/1742-6723.14017)

   Verified observation and implication: The methods explicitly include
   historical Magnesium in Irukandji Study Trial participants together with
   cases from March 2016–April 2020; reference 1 is the McCullagh trial. This
   strengthens the report-level reuse edge to PMID 23039299 from a name-only
   candidate to a well-supported candidate; exact historical subset, linked
   patient identity and unique contemporary count remain unknown. Do not add 39
   to 114 or subtract 39 to infer the modern cohort. Published data-availability
   statement restricts source data for privacy/ethics and directs enquiries to
   the authors. No request or patient data acquired. Retrospective medication
   utilisation is not episode cost, causal effectiveness or safety proof.

3. Source: [McGee et al. 2023, PMID
   37272501](https://doi.org/10.1002/14651858.CD009688.pub3)

   Verified observation and implication: Cochrane review searched to 27 October
   2022; includes nine trials, 574 participants across jellyfish types, only one
   relevant parenteral Irukandji trial with 39 participants and no outcome data
   relevant to its specified synthesis. Do not count the review or its 2013
   predecessor as new independent cases; no pooled Irukandji comparative-effect
   or length-of-stay input for cost-effectiveness established.

4. Source: [Rathbone et al. 2017, PMID
   27748058](https://doi.org/10.1111/1742-6723.12694)

   Verified observation and implication: Earlier magnesium systematic review
   included nine articles, one randomised trial; heterogeneous evidence
   insufficient for a definitive treatment conclusion. Reports are not
   independent observations; no additional economic data established.

5. Source: [2025 probable Florida Keys case, PMID
   40763722](https://doi.org/10.4269/ajtmh.25-0217)

   Verified observation and implication: New bibliographic lead documents a
   probable clinical syndrome case outside Australia, with uncertain causal
   identification; case report, not an incidence denominator or a Queensland
   costing cohort.

PubMed exact-ID retrieval requested 35638940, 23039299, 37272501, 35843606,
23379465 and 27748058: six returned, none missing or abstract-truncated; the two
commentary records (35843606, 23379465) have no abstracts and are not
independent studies. Publisher HTML/abstracts and bibliography support the reuse
interpretation; direct primary table rendering was unavailable. A focused PubMed
refresh, `Irukandji[Title/Abstract] AND (2023:2026[pdat])`, publication-date
sort, maximum 50, reported six hits and returned five without continuation.
Returned PMIDs 42731606, 40763722, 37572796, 37272501, 37251904; the first has a
future issue date relative to this check, and molecular/animal reports are
outside this clinical resource-use review. No claim of complete search coverage
or absence of subsequent studies. Retain the 26 November literature ledger
unchanged as historical evidence.

**Decision:** retain the original hospital-perspective cost-of-illness and
QWAU/GENWAU question under V01; comparative cost-effectiveness remains
conditional on reliable independent clinical and economic data. The public
evidence has a material dependence/ascertainment limitation, not an identified
computational gap. Use existing source reconciliation and extraction contracts;
no new clinical dataset, model execution, local agreement, estimated funding
rate, cost imputation, or new scientific admission. Statewide historical price
evidence and its unresolved phase conflict are already recorded in
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30#issuecomment-7449224020).
No further acquisition automation for the failed sources.
