# V01 source-bound addendum: administrative units and numerator definitions

Date: 11 December 2026 (Australia/Brisbane). Prepared against repository main
`9a2fdc8c91ea3e9e141748a4011129e5a47a37ea`.
This independently reviewed source-bound addendum changes no frozen N1, first-results
input, result, denominator or fitted effect.

## Unit correction

The earlier umbrella wording “hospitalisations/separations” should be made
source-specific.

**AIHW Contact with animals 2021–22:** the estimand is an **estimated index
injury hospitalisation case**, intended to approximate an injury incident that
led to admission. The source starts with NHMD episode records but excludes
transfer-in admissions; statistical admissions to nonacute care; and nonacute
episodes carrying additional diagnosis Z50 (care involving rehabilitation procedures). Multiple separate injury
incidents in one person can count separately. These are neither raw separation
counts nor a count of distinct patients. The report covers public and private
hospital records and uses a nominal external-cause selection rule.
Source: [AIHW technical notes](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/technical-notes), sections “Injury case
identification”, “Estimating index cases, not counting separations” and
“Categorising external causes”.

**AVIP 2002–2020:** the article describes acute-care admissions/separations
(care type 1.0) in **public hospitals**, excluding other care types and transfer
separations. Tables 1–3 define cases using an external cause X20 in the record.
The abstract and results instead call X20 a principal diagnosis alongside T63.0.
X20 is the external-cause criterion used in the tables; T63.0 is the
principal-diagnosis toxic-effect criterion in Table 4. Keep the competing source
descriptions visible and do not silently convert them into a single exact
microdata query. The paper shortens X20's snake-and-lizard label to “snakes”
because of the Australian context; that does not independently validate every
animal identification.
Source: [AVIP article](https://journals.plos.org/plosntds/article?id=10.1371/journal.pntd.0013763), Methods, Tables 1–4.

**Implementation:** change future display labels to “AIHW estimated injury
hospitalisation cases” and “AVIP reported acute-care hospitalisation cases
(transfer separations excluded)”; retain each source's inclusion/exclusion
fields. The two studies differ in scope, care selection, years and cause
definition, so the existing separate analysis streams remain correct.

## AIHW: keep three diagnosis/cause questions distinct

The frozen workbook projection remains authoritative for the previously
selected workbook cells. The current official webpages still disagree in places.
No published correction was identified in the bounded searches performed.

| Source and selection | Published count | Meaning |
|---|---:|---|
| Frozen workbook Table 6 E20; Table 9 D7 | 2,887 | All selected injury cases whose nominal external cause is in AIHW's administrative venomous-animal category |
| Frozen workbook Table 9 D4 | 2,173 | “Poisoning or toxic effect” principal-diagnosis injury type **within that venomous external-cause category** |
| Live wildlife narrative | 2,867 | Narrative statement of all venomous-animal injury hospitalisations |
| Live injury narrative | 2,293 | Narrative toxic-effect count presented as a subset of 2,867 |
| Live injury webpage Table 8, column A total | 2,292 | Listed T63 principal diagnoses among cases whose nominal external cause is **contact with animals within the report scope** |
| Live injury webpage Table 8, column B total | 81 | Listed T63 principal diagnoses with other external causes, excluded from the report's main animal-contact scope |
| Live injury webpage Table 8, A+B total | 2,373 | All listed diagnosis rows across both cause scopes |

The five Table 8 column A counts are 1,595; 341; 167; 167; 22, summing to 2,292.
Column B sums to 81 and the row totals sum to 2,373. This is a consistency check
on **published aggregate cells**, not new patient analysis.

The 2,173 and 2,292 figures have different stated external-cause selections;
do not describe their 119 difference as a known error or as a resolved
unreported subgroup. No joint cause-by-diagnosis table was acquired to allocate
that difference. The 2,293 narrative differs by 1 from its own Table 8
column A total, while the 2,867 narrative differs by 20 from the frozen
workbook's 2,887. Preserve each exact source value and its selector.
Table 9's 75.3% is consistent with 2,173/2,887, but that arithmetic does not
establish that another source value has been officially corrected.

The source includes bee allergy in its administrative venomous-animal class
and prints the code `Y37.61`. Retain this as the source's literal code, not an
independently validated ICD-10-AM classification. The category does not
establish toxin-mediated envenomation. Table 9's “poisoning or toxic
effect” matrix grouping and Table 8's enumerated T63 diagnoses must retain their
different definitions.

Source links:
[AIHW technical notes](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/technical-notes);
[types of injuries/Table 8](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-injuries);
[venomous-animal narrative](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/types-of-animals/wildlife-and-venomous-animals).
Frozen cell source: repository
`research/releases/2026-12-10-v01-aihw-animals/aihw-animals-2021-22-aggregate-cells.csv`,
SHA256 `65e5d6a91dd70324223b734247a98312a46554a348d69df8806a22be19a8b349`.

## AVIP: preserved inconsistencies and supported denominator

Publisher JATS was re-retrieved successfully: 113,065 bytes; SHA256
`da0f0b3b7161946b0a98aed4bc99163d665de636d70d1a0cb153a2c71ce48dbd`.
It still contains the same six tables. The table totals support:

- 10,763 overall reported cases.
- 10,291 cases in the listed Table 4 animal rows.
- 4,529 T63.0 cases in Table 4.
- 1,184 cases with antivenom administered in Table 4 (not ampoules or doses).
- 1,184/4,529 = 26.1% at the source's displayed precision, consistent with
  Table 4 and the author summary's approximate one-in-four wording.
- The discussion's 33.5% and one-third wording do not agree with that denominator.

The geographic residuals 141 (state) and 166 (remoteness), and the 472 difference
between overall cases and Table 4, remain unallocated. Percent rounding cannot
explain a difference in integer case totals. The article does not explicitly
label those residuals as missing data, overseas residence, lizard cases or
another cause; do not assign a reason.

The Crossref record retrieved on 11 December 2026 has publication date
15 December 2025, an empty relation object and no update-to/updated-by
field. Current publisher text and bounded primary-domain correction searches
did not identify a correction. This is a **negative search finding**, not proof
that no correction exists anywhere. No author/custodian contact was made.

## Acquisition status and next consumer

Ordinary native HTTPS retries on 11 December 2026 returned 403 for both
24 November 2026 Injury in Australia workbooks and for the older Contact with
animals PDF. No credentials, blocked-endpoint bypass or fabricated file receipt
was used.

The next executable aggregate consumer can validate and display:

1. Source-specific case-unit definitions.
2. Workbook Table 9 and webpage Table 8 as different numerator/selector pairs.
3. Published table arithmetic and unallocated discrepancies.
4. Exact dates, URLs, version hashes and rights attached to every source.

It should not merge these datasets, infer the missing categories, recompute
population rates without the original denominators, or fit antivenom effects.
The current 116-patient clinical results and linked 14-pair results remain unchanged.

