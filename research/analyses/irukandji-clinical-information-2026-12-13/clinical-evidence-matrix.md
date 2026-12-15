# Irukandji clinical information: primary-source domain matrix

Reviewed 13 December 2026 against repository revision
`9f8f4367863d90bac7d8c4351d54bba4e1eb73d8`. This bounded clinical-documentation
resource identifies what to represent and how to qualify it. It supplies no
patient-specific recommendations, prevalence estimate, new treatment protocol,
species diagnosis or independent clinical validation. Public bibliographic
metadata are in `literature-source-inventory.json`; clinical narratives are not
reproduced.

## What is already complete, and what this adds

The received V01 package already reviews all 1,013 source-classified sting
records and 51 released fields for source/report/care assertions, with preserved
initial decisions, adjudication and uncertainty. Its frozen sweating comparison
is complete within its declared scope. The useful new increment is a consistent
clinical semantic codebook and a complete finite-source literal audit of the 17
selected clinical/narrative fields, alongside the prior 51-field source/care
audit. That increment is descriptive and post-exposure; it must not be described
as a newly untouched test set or used to revise the earlier freeze.

The 1,013 sting records are a mixed source collection, not 1,013 confirmed
Irukandji cases or independent patients. Each clinical assertion must retain the
source's population and diagnostic certainty. No source-key count is a
prevalence denominator.

## Clinical domain matrix

| Domain | Source-grounded reason to include it | Required representation and limit |
| --- | --- | --- |
| Syndrome attribution and species evidence | Huynh et al. distinguish syndrome-consistent presentations, local-only symptoms and selected nematocyst identification; two species-attributed cases had only local symptoms. [H03] | Separate source syndrome assertion, diagnostic rule, source species name and identification method. A species label is not proof of syndrome; a syndrome label is not proof of species. |
| Onset and duration | Northern Territory presentations include variable symptom onset; the Torres Strait series explicitly reports variable onset and recovery. [N09, T11] | Preserve exact source interval, units, anchor and approximation. Sting time, symptom onset, presentation, peak severity and recovery are different clocks. Do not impose one universal onset cutoff. |
| Local sting findings | Broome records included visible skin findings and cases without them. [B04] | Distinguish sting-site pain, visible lesion, body site and explicitly absent skin findings. An undocumented mark is not an absent mark. |
| Pain | The long-term Cairns study identifies pain as a major domain; Broome records location and reported intensity. [C13, B04] | Retain body site, stated intensity, duration, recurrence and reporter. Analgesic receipt or dose is a separate observation, not automatically a validated pain/severity measurement. |
| Autonomic and physiological findings | Diaphoresis appears in the Cairns series; Northern Territory records hypertension and other systemic findings. [C13, N09] | Keep sweating/flushing, pulse and blood pressure separate. Preserve numeric units, measurement time, age context and source interpretation. Do not diagnose hypertension from a number using an invented cutoff. |
| Gastrointestinal symptoms | Nausea/vomiting are prominent in the Cairns clinical description. [C13] | Nausea and vomiting can be separate assertions. A combined `NAUSEA_VOMITING` cell cannot identify which component occurred unless its value or another source span does. |
| Distress and behavioural symptoms | Broome reports distress; the nursing study addresses emotional distress and recorded assessment practice. [B04, S10] | Preserve the source's anxiety, agitation, restlessness or distress wording; do not infer psychiatric diagnoses or equate all terms. |
| Cardiac investigations and complications | Huynh et al. report ECG, troponin and echocardiographic abnormalities in selected tested patients. [H03] | Separate test ordered, test performed, result, unit/reference limit, and diagnosis. Retain the measured subset and selection reason; untested is not normal. |
| Respiratory complications | Pulmonary oedema occurred in the 1996 Cairns series and the Broome cohort. [L98, B04] | Distinguish breathlessness, measured oxygenation, pulmonary oedema, respiratory failure and ventilatory support. A symptom does not establish a complication. |
| Neurological and fatal outcomes | A primary fatal case report documents intracerebral haemorrhage and death with species-identification evidence. [P10] | Retain the described event, attribution, time and source certainty. Case reports establish occurrence, not incidence. Do not count a later description of the same case as another death. |
| Documented management and adverse effects | The magnesium trial and retrospective clonidine study have different designs and findings. [M12, I22] | Separate advised, intended and administered treatment; include treatment timing and explicitly described adverse effects. Source use does not establish benefit. Never convert a case-series observation into a causal recommendation. |
| Disposition, recovery and follow-up | L98 reports discharge/high-dependence care; H03 includes selected follow-up observations. [L98, H03] | Separate ED discharge, observation, ward/ICU admission, retrieval, ongoing symptoms and documented follow-up. Discharge is not verified complete recovery; absence of follow-up is not absence of sequelae. |
| Reporting origin and care chronology | S10 demonstrates prior work on assessment documentation; current official assessment guidance also distinguishes sting time and first aid. [S10, QH] | Reuse the completed source-care ledger. A reporting layer or named hospital does not establish first actual reporter, first actual care, ordered transfer or a complete pathway. |

The current Queensland Primary Clinical Care Manual lists delayed generalised
pain, distress, gastrointestinal and autonomic symptoms, with
cardiac/respiratory complications and possible delayed cardiac effects. It
supports the domains above as clinical documentation context, not a new
extraction reference standard. The inspected controlled online version was
edition 12 (2025), v1.03, incorporating July 2026 updates. [QH]

## Study design, denominators and interpretation

| Primary source | Verified design or count | Consequence for use |
| --- | --- | --- |
| L98 | 62 Cairns emergency patients in 1996; earlier 30-case reuse documented in the [received primary reconciliation][source-1]. | Preserve the reported study unit and known subset. Do not sum overlapping Cairns reports. |
| H03 | 128 marine-sting presentations, 116 syndrome-consistent cases, 50 selected skin-scraping participants. Troponin measured in 103; echocardiography in 18 of 25 with elevated troponin. | The scraping component is nested; each investigation has its own measured denominator. Species identification and outcome sampling are selected. |
| C13 | Retrospective Cairns/Barnes sources; the [received primary reconciliation][source-2] establishes 347 selected hospital envenomations and outcome-specific denominators. | Earlier Cairns periods may overlap; there is no participant crosswalk to eAtlas. |
| B04 | 137 forms screened; 26 excluded for mixed reasons, then 23 non-Irukandji presentations excluded, leaving 88 syndrome cases. | The difference between forms, medical records and analysed cases is substantive. Exclusions cannot be reassigned to one reason without data. |
| N09 | 87 people from prospective standardised collection plus retrospective identification in the Northern Territory. | Regional comparator with a different ascertainment design; no eAtlas membership established. |
| M12 | Double-blind randomised magnesium/placebo comparison; 39 enrolled. No demonstrated benefit for the reported analgesic or length-of-stay outcomes. | A small negative trial is not proof of equivalence, and historical use alone is not evidence of efficacy. |
| I22 | Retrospective 114-case dataset includes earlier magnesium-trial participants. Lower opioid use was associated with clonidine exposure; one hypotension episode reported. | Observational association is vulnerable to confounding; explicit trial reuse prevents counting all 114 as a new independent cohort. |
| T11 / F25 | Eight suspected Torres Strait cases; a later probable Florida Keys case report. | Retain suspected/probable labels and unknown organism; do not promote international Irukandji-like reports to confirmed C. barnesi cases. |

The primary 2003 letter [A03] explicitly follows up the patient previously
reported in 2001 [A01]. This is a defensible report relationship, not a second
individual. A possible relationship between older fatal reports and later
species reinterpretation requires full-text confirmation before any further
merge; similar age, outcome and biomarker value are insufficient by themselves.

## Minimal usable codebook

For each source field or assertion retain: record identity; field/version; value
or exact private span; domain and concept; assertion status; experiencer;
temporal context; quantitative value/unit/anchor where explicit;
diagnosis/species certainty; population assignment; report/dependence group;
initial decision; reviewer concern; adjudicated decision; and reason for
exclusion or abstention. Public outputs should contain aggregate coverage and
source metadata, not identifying narratives or row-to-report maps.

Use distinct states for explicit presence, explicit absence, uncertain
assertion, unresolvable assignment and not documented. A blank field, a
schema-absent field and a negative statement are distinct. Broad narrative
nomination may aid review but cannot itself create a supported clinical
assertion. When multiple incompatible source values occur, retain the conflict
and provenance rather than silently pick one. Preserve source-provided terms
without applying new clinical thresholds.

A complete finite-source audit can report all examined records, fields and
eligible statements; supported information; explicit negatives; conflicts;
unresolvable assignments; and not-documented states. It cannot prove that the
source captured all clinical care or all symptoms. Human review effort remains
unmeasured unless actual human timing exists; agent-session duration is not
clinician time saved.

## Novelty and feasible remaining source work

Clinical manifestations, severe complications and nursing-documentation
shortcomings have substantial prior art. The strongest potential contribution
remains this exact source-version reconciliation, provenance-preserving semantic
audit and measured extraction limitations. No first-ever symptom, biological
mechanism or new population-level risk is established.

This increment covers the semantic codebook for all 51 headers and the reviewed
literal inventory for the 17 selected clinical/narrative fields, with preserved
adjudication and aggregate coverage beside the existing frozen results. Other
fields retain source values and prior source/care decisions; they are not newly
normalized or phenotyped. Additional original report retrieval can improve
selected assertions only where public source identity and permitted access are
established. Native workbook properties, unreleased records, person/event
crosswalks and complete first-contact histories are source gaps; an audit can
explicitly complete their feasibility disposition without inventing answers.
Full-text retrieval of all historical reports is not claimed here.

The broad PubMed query returned 113 matches, of which 112 bibliographic records
were hydrated across three pages; the discrepancy is retained in the inventory.
Selected supporting abstracts were retrieved in full. This is a bounded evidence
audit, not a systematic-review completeness claim. A paediatric fatality paper
returned by the query concerns Chironex fleckeri and is explicitly excluded from
Irukandji fatality evidence.

## Sources

- [L98] Little and Mulcahy, 1998. [PMID 9887916][source-3].
- [H03] Huynh et al., 2003. [PMID 12492390][source-4]; [publisher full
  text][source-5].
- [C13] Carrette and Seymour, 2013. [PMID 23508658][source-6].
- [B04] Macrokanis, Hall and Mein, 2004. [PMID 15588216][source-7]; [publisher
  full text][source-8].
- [N09] Nickson et al., 2009. [PMID 19409658][source-9].
- [S10] Sando, Usher and Buettner, 2010. [PMID 20500249][source-10].
- [P10] Pereira et al., 2010. [PMID 20507250][source-11].
- [M12] McCullagh et al., 2012. [PMID 23039299][source-12].
- [I22] Isman, Seymour and Little, 2022. [PMID 35638940][source-13].
- [T11] McIver et al., 2011. [PMID 22000547][source-14].
- [F25] Viradia et al., 2025. [PMID 40763722][source-15].
- [A01] Little, Mulcahy and Wenck, 2001. [PMID 11314837][source-16].
- [A03] Little and Seymour, 2003. [Primary follow-up letter][source-17], DOI
  10.5694/j.1326-5377.2003.tb05738.x.
- [QH] Queensland Health and RFDS Queensland Section. [Primary Clinical Care
  Manual, edition12, v1.03][source-18], printed page227.


[source-1]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/qualification/v01-issue30-2026-12-12/primary-publication-reconciliation.json
[source-2]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/qualification/v01-issue30-2026-12-12/primary-publication-reconciliation.json
[source-3]: https://pubmed.ncbi.nlm.nih.gov/9887916/
[source-4]: https://pubmed.ncbi.nlm.nih.gov/12492390/
[source-5]: https://www.mja.com.au/journal/2003/178/1/severity-irukandji-syndrome-and-nematocyst-identification-skin-scrapings
[source-6]: https://pubmed.ncbi.nlm.nih.gov/23508658/
[source-7]: https://pubmed.ncbi.nlm.nih.gov/15588216/
[source-8]: https://www.mja.com.au/journal/2004/181/11/irukandji-syndrome-northern-western-australia-emerging-health-problem
[source-9]: https://pubmed.ncbi.nlm.nih.gov/19409658/
[source-10]: https://pubmed.ncbi.nlm.nih.gov/20500249/
[source-11]: https://pubmed.ncbi.nlm.nih.gov/20507250/
[source-12]: https://pubmed.ncbi.nlm.nih.gov/23039299/
[source-13]: https://pubmed.ncbi.nlm.nih.gov/35638940/
[source-14]: https://pubmed.ncbi.nlm.nih.gov/22000547/
[source-15]: https://pubmed.ncbi.nlm.nih.gov/40763722/
[source-16]: https://pubmed.ncbi.nlm.nih.gov/11314837/
[source-17]: https://www.mja.com.au/journal/2003/179/11/another-cause-irukandji-stingings
[source-18]: https://www.health.qld.gov.au/__data/assets/pdf_file/0022/1447051/PCCM_full.pdf
