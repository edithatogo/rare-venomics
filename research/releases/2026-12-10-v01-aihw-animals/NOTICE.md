# AIHW contact-with-animals aggregate tables

Based on Australian Institute of Health and Welfare material.

This format-only projection preserves the populated cells of Table1 through Table10 in the AIHW workbook **Injury hospitalisations due to contact with animals in Australia, 2021–22**. It retains all 1,366 cell values, source coordinates, number-format identifiers and custom number formats. Numeric literals are copied without conversion or recalculation. All 25 literal `n.p. ` suppression markers, their trailing spaces, explanatory notes and source credits are retained.

The source measures published injury hospitalisation aggregates under AIHW's stated case-selection exclusions. These are not a supplied person-level or event-level dataset, a count of unique people, an unfiltered count of all hospital separations, or evidence of individual clinical outcomes. No suppressed value is estimated, reconstructed or treated as zero. No linkage or statistical inference is performed.

## Source and attribution

- [Official data page](https://www.aihw.gov.au/reports/injury/contact-with-animals/data).
- [Official original workbook](https://www.aihw.gov.au/getmedia/0085eb50-d268-4c78-961a-ecc7e7aa675b/aihw-injcat-237-data-tables.xlsx).
- Original workbook: 169,784 bytes; SHA-256 `55ef1591de30092a741f6de7c19fe4c3765942b1e68328f3cda4d374e9dfe8a5`.
- Preserve the original table credits to AIHW National Hospital Morbidity Database and ABS National, state and territory population.
- [AIHW copyright and attribution policy](https://www.aihw.gov.au/copyright), including its [Creative Commons Attribution 4.0 International licence](https://creativecommons.org/licenses/by/4.0/), exceptions and separate-notice precedence.

The published workbook includes artwork excluded from AIHW's general CC BY terms. That original workbook, its logo and all embedded graphics are absent from this release. The projection also omits the Contents sheet, Table11 through Table14, other embedded/custom XML and relationships, and layout/style material apart from cell number-format identity. No artwork or third-party codebook is relicensed. Two preserved table notes refer to Table14; consult the official original for that omitted mapping. The retained values, notes and credits do not imply AIHW endorsement.

## Receiving and limits

The exact original was acquired through the official page's download link and its ordinary same-host lowercase redirect. Its byte hash and all 57 unique ZIP-member CRCs were checked. An independent receiver compared every projected cell, literal value, source coordinate and number format against the original workbook. All 1,366 cells matched, with no missing, duplicate or extra rows.

The CSV columns are `sheet`, `cell`, `type`, `value`, `number_format_id` and `custom_number_format`. `type=string` denotes decoded source text; `type=n` preserves the original stored numeric literal. An empty custom format means the source uses the identified built-in workbook format. Empty spreadsheet cells are absent and retain their original position through source coordinates; omission does not mean zero. Read the original table headers, units and footnotes together with any numeric value.

The current-use institutional determination is received. This release adds only reviewed public aggregates and project-authored provenance. It supplies no clinical-event microdata, independent annotation, scientific admission, N1 freeze, model input or new scientific consumer. Actual Hub publication remains subject to the existing exact-main protected publisher and immutable read-back.
