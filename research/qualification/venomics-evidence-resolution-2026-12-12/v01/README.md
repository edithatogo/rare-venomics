# Historical jellyfish source and unit reconciliation

Date: 12 December 2026 (Australia/Brisbane).

The publisher's original October 2017 CSV export is recovered. Exact source
record relationships are qualified; a unique-person or independently adjudicated
event denominator remains unavailable.

## Original published table

The [February 2018 catalogue snapshot][snapshot] retains the original
[download locator][original]. It still redirects through official eAtlas to a
distinct archive. The current catalogue had instead linked its October 2017
label to the November 2018 archive.

The recovered archive is 1,305,845 bytes, SHA256
`3e52eb989b7bd9e9bb9536664cfe587dbc49a0bccd2a70b5ff2a44f5a982bc3c`.
All six members pass ZIP CRC. Its CSV is 117,462 bytes, SHA256
`6bcae337a48217149f217455d656a77fa1c40b671102eeca817ce5ebc3dde42f`.
The remaining members are the original report form, conversion README, metadata
and two images. Metadata records receipt on 19 October 2017 and publication on
23 October 2017.

The README documents Excel-to-CSV conversion. The report form names
`eAtlas_extract_event_20171018.xlsx`; those XLSX bytes are not in the archive.
The recovered published table does not establish workbook formula, formatting
or hidden-sheet equivalence. Generic form-template examples are not project
facts. Strict UTF-8 decoding fails; CP1252 gives a lossless roundtrip. This is an
observed property, not a provider encoding declaration.

[Source recovery](source-recovery.json) records actual routes, hashes, failed
queries and terms. Original clinical rows remain outside public Git.

## Auditable record crosswalk

The [protocol](linkage-protocol.json) and
[source-addition amendment](linkage-protocol-amendment-1.json) precede their
selected value checks. Nonselected decoded fields are discarded immediately;
no narrative, name, age, location, individual date or time is inspected or
emitted.

All 265 original keys equal the historical service keys and occur in the
1,081-row expanded table. Event type, year and month agree on every shared key.
Other columns are not declared equivalent; earlier day/time differences remain.

| Source category | October 2017 | November 2018 | Source unit |
| --- | ---: | ---: | --- |
| Sting | 228 | 1,013 | Reported sting case record |
| Specimen | 36 | 61 | Collection or photograph; one or more specimens |
| Salp | 1 | 7 | Separate category outside the sting-case denominator |

[CSIRO occurrence versions][ipt] 1.0, 1.10 and 1.11 each contain 1,081 records.
Every `id`, `occurrenceID` and `catalogNumber` equals that row's exact expanded
`CSIRO_ID`. All comparable selected fields agree across versions. Version 1.0
has 57 columns; later versions have 66. Absent optional fields remain distinct
from present blanks.

No selected version populates `eventID`, `organismID` or `individualCount`.
`organismQuantity` is one in every record, which does not identify independent
people. Occurrence year and month are blank in every version; the temporal
agreement above concerns the original, service and expanded eAtlas tables.
All records, including specimens and salps, have `HumanObservation`. The
[Darwin Core term][dwc] describes an observation process, not a human patient.
The [unit contract](unit-mapping.json) therefore accepts source-record linkage
and retains unknown event/person relationships. The report-declared 1,268
records still lack a release crosswalk to the 265/1,081 extracts.

## Replay and remaining evidence

[qualify.py](qualify.py) reuses the pinned structured CSV reader and month parser.
It checks hashes, CRC, schema, row widths and unique keys. Six malformed-source
controls use entirely invented rows and reject duplicate keys, wrong widths,
conflicting schema, external XML, unexpected archive members and wrong hashes.
[execution.json](execution.json) retains the initial absent-column rejection
and explicit-presence repair. It also records an independent-review finding:
the first control implementation reused source rows, contrary to the declared
invented-fixture protocol. The repaired controls use the observed metadata
schema with two invented rows; source projection remains a separate check.

```sh
python qualify.py --repo-root /path/to/rare-venomics \
  --source-root /path/to/private/originals --output /path/to/aggregate.json
```

[Qualification output](qualification.json) contains aggregate checks only.
eAtlas attribution and metadata conditions remain. CSIRO's occurrence product
retains its separate CC BY-NC 4.0 notice; no raw mirror is selected.

The remaining evidence is an adjudicated event crosswalk with duplicate/report
decisions and, where repeat people matter, a permitted de-identified person key.
No names, reidentification, custodian communication or clinical effects are part
of this increment. Source-record reconciliation does not supply those missing
identities or scientific admission.

[snapshot]: https://web.archive.org/web/20180224152018id_/http://eatlas.org.au/data/uuid/09311b48-e6f1-484f-945b-8a5b5bfba232
[original]: https://eatlas.org.au/pydio/data/public/au_nesp-twq-2-2-3_csiro_venomous-jellyfish-db_extract_20171018-zip.php
[ipt]: https://www.marine.csiro.au/ipt/resource?r=nesp_venomous_jellyfish&v=1.11
[dwc]: https://dwc.tdwg.org/list/#dwc_HumanObservation
