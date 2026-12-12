# V01 patient units, clinical clocks and Australian aggregate question

Qualification date: 11 December 2026. Source base:
`d09702ba4de6bfa8e853c80622bd8f31a471a50e`. This package establishes a
reviewable patient-level representation and two bounded questions. It does not
freeze N1, fit a clinical model or complete the wider V01 scientific track.

## Decision

Proceed with the **116-patient cohort as a descriptive longitudinal study**,
using admission-relative clinical time and patient-level denominators. Begin
with measurement completeness and operational coagulation ascertainment. The
available observations support that question; they do not support an
antivenom-effectiveness comparison or a cohort-wide snake-species assignment.

Define the **Australian question separately**: the distribution of published
injury-hospitalisation burden associated with venomous-animal contact in
financial year 2021–22. Use the received AIHW aggregate projection as the primary
source. AVIP's 2002–2020 snake-contact public-hospital acute-separation tables
provide historical context and a
denominator audit, not additional people to append to either cohort.

[protocol.json](protocol.json) fixes the proposed units, variable semantics,
families, exclusions and remaining admission conditions for independent review.
[qualification.json](qualification.json) records the actual source-bound checks.

## 1. The 116-patient cohort

The source is Yu Zhang's
[Zenodo version 2.0](https://doi.org/10.5281/zenodo.24753265), released
2 December 2026. Its README and revision log govern this release's definitions.
The [associated data descriptor](https://doi.org/10.1038/s41597-026-08250-8)
describes the earlier 68-patient cohort and contains definitions since corrected
in v2. Dataset corrections are not a formal journal correction.

### Units and overlap

Observed counts and qualified interpretations:

- **Patient/admission rows: 116.** One source-reported hospitalised patient and
  one admission row per unique patient key.
- **Original/added patients: 68 / 48.** Original patients retained in the
  expansion; not two independent study cohorts.
- **Recorded laboratory samples: 831.** Samples/panels nested within patients;
  not 831 independent people.
- **Laboratory results: 14,589.** Analyte observations, including repeated
  measures and follow-up.
- **Treatment entries: 774.** Recorded product/quantity/time entries; not
  independently verified administrations.
- **Local analytes: 63.** Local test codes, with 62 populated LOINC mappings and
  PTA unresolved.

All patient keys, sample/analyte keys and patient/treatment-record keys are unique
at their proper levels. All patient foreign keys resolve; laboratory age/sex
agree with the patient table. Every patient has laboratory and treatment
records. The five CSVs reproduce the workbook's values, headers and row order
under the documented numeric and whole-second display conventions. They are
alternative representations of the same data, never additional observations.

These checks support the source's declared biological unit. They do not prove
real-world identity or independently exclude undocumented readmissions. The
48 added records use broader treatment recording than the original 68; release
membership must not be interpreted as a treatment effect or biological batch.

### Relative time established

Admission is time zero. Derive each source event's elapsed admission-hours from
its shifted timestamp and that patient's shifted admission. The secondary bite
clock adds the reported bite-to-admission delay. Both duplicate legacy delay
columns agree for all patients. All 116 length-of-stay values equal the ceiling
of elapsed admission-to-discharge days.

All stored relative times agree with recomputation within the one-second
tolerance: maximum discrepancies are **0.006 seconds for laboratory records**
and **0.0012 seconds for treatment records**. There are 14,557 inpatient
laboratory observations and 32 post-discharge observations in two samples from
one patient. The source explicitly documents those samples as follow-up; they
remain available separately and are excluded from inpatient assessment.
All 774 treatment timestamps fall inside their recorded admissions.

The source field called `Collection Timestamp` is not uniformly verified
venepuncture time: added-cohort records use laboratory sample receipt times.
Preserve that distinction. The patient-specific date shifts preserve intervals
within a patient, not calendar relations between patients. No seasonality,
weather association, calendar incidence or true-date reconstruction is admitted.

### Measurement support for the selected question

The following are observed **coverage/QC counts**, already seen in this
qualification. They are not prospectively blinded scientific results.

Windows are admission-hours. "At start" counts patients still admitted at the
window start; the remaining columns count patients with the named marker(s)
available within that window.

| Window (h) | At start | FIB | INR | D-dimer | All three |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 to <24 | 116 | 115 | 115 | 108 | 108 |
| 24 to <48 | 110 | 46 | 46 | 44 | 44 |
| 48 to <72 | 92 | 38 | 38 | 36 | 36 |
| 72 to <168 | 66 | 42 | 42 | 42 | 41 |
| Any inpatient time | 116 | 116 | 116 | 112 | 112 |

None of these three markers has a nonnumeric missing-result entry, but missing
measurement times remain material. Later sparse observations cannot be labelled
recovery or normality; discharge and clinically selected testing change the
observed denominator. The start denominator includes a patient discharged
exactly at that boundary, consistent with the closed inpatient endpoint; one
patient is discharged exactly at 48 hours. It does not imply a complete further
day of follow-up. All three markers are recorded at a common inpatient
timestamp for 112 patients, although the source's any-inpatient syndrome flags
do not require their abnormal results to occur simultaneously.

There are **38 patient/analyte/timestamp keys with multiple sample IDs**;
13 have differing values, units or censoring labels, including one key each for
FIB, INR and D-dimer. Distinct sample IDs must survive. A first-value summary
cannot silently choose the first CSV row when earliest measurements tie.

The source also contains 160 censored laboratory boundaries and 15 nonnumeric
missing results. Treat those states separately. Blank units in 283 HCT and 307
INR records do not make their results missing. D-dimer is in DDU, not FEU.
Five potential duplicate treatment signature pairs remain unresolved; matching
product, quantity and time is insufficient to delete an administration.

### Selected clinical design

The first question is **measurement completeness and ascertainment**: how much
of the first 24 admission-hours is represented by the three markers, and how
would the patient's operational flag category differ when later inpatient
measurements are included? Use the source's FIB/INR/DD thresholds only as
dataset-defined flags. A change in category describes observation and
ascertainment; it does not by itself establish biological deterioration,
treatment benefit or clinically confirmed VICC.

Retain all 116 patients in the cohort accounting and explicitly identify the
evaluable paired denominator. Keep unmeasured and interval-indeterminate
results separate from negative flags. Patient-level resampling, if later
selected, must preserve all within-person measurements. The code here performs
no flag-effect contrast, hypothesis test, clustering or treatment model.

## 2. Australian aggregate burden

The received AIHW
[Table1–Table10 projection](../../../releases/2026-12-10-v01-aihw-animals/NOTICE.md)
contains 1,366 source cells, including all 25 suppression markers. Each marker
is `n.p.` followed by one trailing space; those spaces remain in the source
projection. The projection is pinned to the existing source and immutable
receiving receipt; no new download is needed.
The primary question uses Tables 6, 7 and 9 for **2021–22**.

The workbook's 2,887 venomous-animal injury hospitalisation cases reconcile
across its age/sex summary and a hierarchy-aware animal-category partition.
That partition includes **1,072 bee-allergy cases**. Its administrative
venomousness subtotal must not be renamed confirmed toxic envenomation. Table 9
separately reports 2,173 cases with a poisoning/toxic-effect injury type.
Parents and indented child animal categories must not be summed together.

The [AIHW technical notes](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/technical-notes)
define injury-case exclusions, financial-year midpoint population denominators
and age standardisation to the 2001 Australian population. Preserve the source's
published crude and standardised rates as distinct measures; population cells
needed for independent rate recomputation have not been acquired. This is a
hospitalisation measure, not unique people or community envenomation incidence.

Two source reconciliation issues are retained:

- AIHW's [narrative](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-animals/wildlife-and-venomous-animals)
  gives 2,867 venomous-animal hospitalisations, while its frozen workbook and
  [state table](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/where-are-people-injured)
  give 2,887. The
  [injury narrative](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-injuries)
  gives 2,293 toxic-effect cases versus the workbook's 2,173. The workbook is the
  pinned analysis source; the differences are unresolved, not silently corrected.
- In [AVIP](https://doi.org/10.1371/journal.pntd.0013763), the 10,763 overall
  public-hospital acute separations reconcile by age and sex, but state
  categories sum to 10,622,
  remoteness categories to 10,597, and Table 4's case denominator is 10,291.
  Their residuals are unexplained source differences, not imputed people.
  Table 3 contains counts/percentages despite a rate caption. Antivenom
  numerator 1,184 divided by the toxic-effect denominator 4,529 gives 26.1%,
  consistent with the table and inconsistent with the discussion's 33.5%.

Use AVIP as a historical benchmark and reconciliation exercise. Its calendar
years, snake-only public-hospital scope and exclusion of transfers and other
care types differ from AIHW's
financial-year all-animal injury case definitions. Do not pool them, derive
person-level links or fit new time trends from published regression estimates.
Any future AIHW time series must preserve its explicit 2017–18 NSW
admission-policy break. Latest 2024–25 sources remain unreceived, so this package
does not claim a current national-burden update.

## Novelty, alternatives and review boundary

[n0-searches.json](n0-searches.json) records actual dated web searches, primary
source matches and failures. The earlier descriptor already proposed laboratory
trajectories and treatment-timing research. The bounded contribution is
patient-weighted, timing-aware ascertainment with v2 correction provenance,
not the first snakebite trajectory study. The Australian results are already
published aggregates: proceed as a benchmark/definition audit within the wider
programme, not as a new independent epidemiological cohort.

The strongest competing explanation for an apparent clinical trajectory is
clinically selected sampling plus discharge and timestamp semantics. The
strongest alternative to a population contrast is changing case definitions,
coding or denominators. This qualification explicitly attempted to falsify
unit independence, clock consistency, specimen-key uniqueness, value equality
and aggregate denominator coherence; the unresolved observations remain visible.

Independent exact-candidate review and an analysis-specific N1 are required
before new inferential fits. This is not a new blanket institutional approval
request: the recorded current-use determination remains applicable.

## Reproduce

From the repository root, supply the existing acquired source cache:

```sh
python research/qualification/venomics-designs-2026-12-11/v01/qualify.py \
  --cache /path/to/acquisition/publisher-cache \
  --out /path/to/qualification.json \
  --private-out /path/outside/repository/new-private-run
```

The exact reviewed manifest and every selected original are verified before
parsing. The script reuses the repository's bounded XLSX reader and Python's
standard library. It never executes `run_validation.R`. Optional derived tables
contain patient keys and relative clocks, so the script rejects an output
directory inside the repository and writes them only to a new external
location. Public receipts contain counts/contracts/hashes and no patient rows.
No raw or derived patient table is included in this Git candidate.
