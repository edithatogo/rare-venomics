# V01: original expanded source and historical records received

10 December 2026, Australia/Brisbane. The custodian's public download now
resolves and the original November 2018 archive has been received, hashed
and checked. The [source receipt](v01-eatlas-event-source-2026-12-10.json)
records the exact HTTP response, archive and CSV identities, actual schema,
record types, literal field coverage and source terms. The advertised public
geospatial service also supplies the 265 historical records as a distinct
service export. No event rows or
clinical narratives are included in this public receipt.

## Exact access result

The [historical catalogue][catalogue] links to a [public custodian share][share]
whose normal download returns the expanded November 2018 release. The
unmodified ZIP is 1,391,675 bytes, with 16 files and one directory; its CRC
checks pass. Its SHA-256 is
`0e6964eebcf4afe5296ddf1afdff60a7ea314d11065a71a3f51f40a34b469515`.
The CSV is 523,416 bytes at SHA-256
`df52a028be50de80035cfceda427716b56c0ffaaeb4caa65606a77b44af7f61d`.

This closes the byte-access gap for that specific expanded public release.
The historical record-access result below does not establish receipt of the
original 2017 workbook bytes or the full unreleased database. The current
source metadata explicitly distinguishes
the released subset from records not yet cleared for release. No custodian
was contacted and no access control was bypassed.

## Historical public service export

The catalogue's [public map service][service] still advertises the October
2017 layer. WMS and WFS capabilities, its feature schema and a count-only
response were received before downloading the advertised feature type.
The service reported 265 records; a request capped at 266 returned all 265.

The unmodified UTF-8 CSV response is 137,849 bytes at SHA-256
`1434a0b6c68b4295b0787624c30bf3bc7381a31f0a7de916461b1b4d36a26946`.
It contains 228 sting, 36 specimen and one salp record, with 48 fields and
265 distinct nonblank `CSIRO_ID` values. The source adds feature identifiers
and geometry and truncates attribute names in its shapefile representation.
The longest observed `REFERENCE` value is 254 characters. Original narrative
completeness, field precision and Excel/CSV byte equivalence are not
established; truncated names are not silently expanded.

An exact source-key comparison, after trimming exterior whitespace, found
all 265 historical identifiers in the 1,081-record expanded source, with 816
additional identifiers in the latter. These versions must not be treated as
independent cohorts or combined by summing their row counts. This is source
record reconciliation, not linkage of people, events or biological specimens.
The exact service response, schema, count, acquisition metadata and available
source terms are preserved privately.

## What the source actually contains

The CSV has 1,081 rows and 51 columns, with no irregular row widths, blank
source keys or duplicated source keys. Its `EVENT_TYPE` literals partition
the rows as follows.

| Source record type | Rows |
| --- | ---: |
| Sting | 1,013 |
| Specimen | 61 |
| Salp | 7 |

These are record counts, not independently confirmed patients, exposure
events, Irukandji cases or animals. A unique `CSIRO_ID` does not exclude
multiple reports of the same event. The 61 specimen records can support a
V02 source-linkage investigation; they do not independently establish
animals, collection units, venom identity or linkage to a clinical record.

The original CSV admits a strict lossless cp1252 decode/encode roundtrip.
The first UTF-8 metadata decode failed and is retained. The companion `.cpg`
describes the shapefile representation and is not used to assert CSV
encoding. The source bytes were not converted or rewritten.

Actual column names resolve several dictionary discrepancies: `TIME`,
`LOCATION_ACCURACY`, `EVENT_ONSHORE_OFFSHORE`, `BLOOD_PRESSURE` and
`NAUSEA_VOMITING` differ from dictionary labels. The receipt records those
differences without silently assigning equivalent clinical semantics.

## Feasible next clinical-source work

Among the 1,013 sting records, 562 have nonempty event-comment literals and
322 have nonempty patient-comment literals. Structured outcome coverage is
much sparser: onset has 54 nonempty literals, treatment 54, discharge 33
and ongoing symptoms nine. Nonempty values may still be unknown markers,
negations or incomplete descriptions. They are not verified measurements,
positive findings or evidence of absence when blank.

This supports the existing V01 sequence: source-stratified clinical QC,
duplicate/publication reconciliation, a structured-only baseline and then
independent annotation of any incremental narrative fields. No treatment
effect, case-fatality estimate or species-specific clinical comparison is
admitted from this profile. The full schema and coverage denominators are
retained so later extraction cannot discard missing or inconvenient records.

## Forecasting code and unrecovered inputs

The official [forecasting repository][code] has moved to the displayed
NESP-TWQ name. Its observed tree contains a README and the version-12 R
analysis script. The script requires `VJD_records_EXTRACT_20180802_QLD.csv`,
environmental inputs, a missing-area file, an ENSO file and a local helper
not included in that two-file tree. The [official code catalogue][code-catalogue]
explicitly identifies permission limits on the separate forecasting dataset.
The received public CSV versions are not
silently substituted for the separate forecasting input. No original model
was executed or claimed reproduced.

The repository README declares CC BY 4.0 International for the code, while
the official code catalogue declares CC BY 3.0 Australia. That discrepancy
remains unresolved for any code redistribution; neither declaration is
silently preferred. The separate event archive declares Attribution 3.0
Australia. No forecasting code was executed or redistributed. Exact
historical-workbook byte identity, forecasting-input and unreleased-record
access remain source-specific questions. They no longer block work on the
received public 2018 subset or historical service projection.

## Rights, privacy and scientific status

The complete source metadata accompanies the retained original archive.
Its attribution, metadata-accompaniment, privacy, no-direct-marketing and
warranty conditions are preserved. The source acknowledgement is:

> Based on or contains data provided by Dr Lisa-ann Gershwin (Australian
> Marine Stinger Advisory Services) and CSIRO.

The repository's existing current-use institutional determination remains
received. This source profile does not issue a new institutional decision,
admit clinical inference or authorise public narrative redistribution.
No source payload was added to Git or the public Hub. N1, independent
clinical units, outcome definitions, annotation and method qualification
remain the existing subsequent scientific decisions.

[catalogue]: https://researchdata.edu.au/venomous-jellyfish-database-223-csiro/1356134
[share]: https://nextcloud.eatlas.org.au/s/Ba944yF4SynNrot
[service]: https://maps.eatlas.org.au/maps/wfs?service=WFS&request=GetCapabilities&version=2.0.0
[code]: https://github.com/eatlas/NESP-TWQ-2.2.3_Jellyfish-early-warning/tree/0577ea59951f4babe3f35301e6be792c34ddb1d5
[code-catalogue]: https://researchdata.edu.au/r-code-analysis-223-csiro/1360980
