# V01 PR197: independent source receiving

**Accepted for structural source receiving; no blocking finding.** This actual independent review binds PR197 head `2fa06f896aabfa714ddf7e8890f2e4c826d9270b`, base `2774763f569f4fcfb0026cac12739c381834b149`, and only its two new V01 aggregate files. Live metadata reports merge `bfd162669696fc4ea845ff0b5d13f53be1eb0ef3`; this receipt was completed after that merge. It does not repeat or replace the separate ClinPGx or hosted integration reviews.

## Original and service bytes

The independently rehashed preserved November 2018 archive matches SHA-256 `0e6964eebcf4afe5296ddf1afdff60a7ea314d11065a71a3f51f40a34b469515`: 1,391,675 bytes, 17 unique members, 16 files and valid ZIP CRCs. Its 523,416-byte CSV matches `df52a028be50de80035cfceda427716b56c0ffaaeb4caa65606a77b44af7f61d` and a strict cp1252 round trip.

| Structural result | Expanded original | Historical service projection |
| --- | ---: | ---: |
| Rows | 1,081 | 265 |
| Fields | 51 | 48 |
| Unique nonblank source-record keys | 1,081 | 265 |
| Sting records | 1,013 | 228 |
| Specimen records | 61 | 36 |
| Salp records | 7 | 1 |
| Irregular row widths | 0 | 0 |

All 90 declared literal-coverage counts across the three source record types match an independent count. Nonempty literals can include placeholders or negations; these are not clinical completeness or positive-outcome counts.

A single unauthenticated request to the exact declared official WFS URL, limited to 1 MB, returned HTTP 200 and 137,849 bytes at the expected SHA-256 `1434a0b6c68b4295b0787624c30bf3bc7381a31f0a7de916461b1b4d36a26946`. Strict UTF-8 parsing passed. The maximum reference-field length is 254 characters. All 265 historical source keys occur in the expanded original; 816 keys occur only in the expanded version. No individual key, narrative, clinical date or coordinate is published here.

This verifies source-version overlap, not person, event or specimen linkage. The service response is a distinct representation; receipt of original 2017 workbook bytes, full narratives or original numeric precision is not inferred. These versions are not independent cohorts and their row totals must not be added.

## Terms and forecasting boundary

The exact archive metadata hash `c6faa30126644d587f2a7a9c418b5da67d88389b83a4450c148c2be74954fb0e` is present and binds the attribution, metadata-accompaniment, privacy, no-direct-marketing and warranty conditions. The [official source catalogue](https://researchdata.edu.au/venomous-jellyfish-database-223-csiro/1356134) corroborates its public-subset scope and retained conditions.

The [official forecasting catalogue](https://researchdata.edu.au/r-code-analysis-223-csiro/1360980) declares CC BY 3.0 Australia; the exact [forecasting README](https://github.com/eatlas/NESP-TWQ-2.2.3_Jellyfish-early-warning/blob/0577ea59951f4babe3f35301e6be792c34ddb1d5/README.md) declares CC BY 4.0 International. The discrepancy is real and remains unresolved for code redistribution. The pinned two-file code tree and its named unbundled inputs were checked by source inspection only. No forecasting model was executed and no public extract was substituted for its separately permission-limited input.

## Scope and limits

One actual context, `/root/design_review`, performed the source receiving. This context previously reviewed the aggregate structural profile; it did not author these two PR197 files. The run exited 0 and preserves exact source/receiver hashes privately. No patient linkage, clinical inference, row publication, scientific admission or N1 freeze occurred. Existing institutional current-use determination remains received; no new generic permission is requested.

The previously retained UTF-8 decode failure remains historical. This new HTTP attempt succeeded without retry. WMS/WFS advertisement and count-response hashes are retained by the candidate; this reviewer independently fetched the exact CSV response and checked the official catalogue, but did not independently reacquire all three service metadata responses. The original archive remained unchanged.
