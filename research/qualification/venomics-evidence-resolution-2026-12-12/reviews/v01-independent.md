# Independent V01 source and linkage review

**Decision:** accept the recovered official 2017 CSV, exact source-record
crosswalk and repaired controls. Native workbook equivalence, adjudicated
events, unique people and clinical analysis remain held.

This is one actual independent reviewer agent covering relevant epidemiology,
informatics and governance questions. The reviewer did not author V01 or its
repair; its separate Morbakka authorship does not constitute V01 self-review.
The [structured review](v01-independent.json) binds all eight repaired author
files, six tabular source objects, provenance sources and independent outputs.
Full integrated CI and receiving-main verification belong to the integrator.

## Source chain and file identity

**V01-R1 — accepted.** Independent inspection of the archived February 2018
catalogue found the historical October 2017 download locator. An independent
live request followed that official locator to the distinct 2017 eAtlas share.
Downloading its archive reproduced the exact 1,305,845-byte ZIP and SHA256:

`3e52eb989b7bd9e9bb9536664cfe587dbc49a0bccd2a70b5ff2a44f5a982bc3c`

All six members are unique, safe and pass CRC. Its CSV is 117,462 bytes; its
conversion README and metadata support the stated export provenance. This
disconfirms the concern that the expanded 2018 archive was merely relabelled.

**V01-R2 — bounded acceptance.** The README explicitly describes an
Excel-to-CSV conversion. The report form names the original XLSX, but those
workbook bytes are absent. The candidate correctly withholds formula,
formatting, hidden-sheet and native-workbook equivalence claims.

## Independent aggregate reproduction

**V01-R3 — accepted.** A separate standard-library reader processed only the
four original-source allowlist fields and fourteen occurrence allowlist fields.
It reproduced every comparable author aggregate:

- All 265 historical keys equal the service keys and occur among the 1,081
  expanded keys. Category, year and month disagreements are zero.
- The historical source has 228 sting, 36 specimen and one salp record; the
  expanded source has 1,013, 61 and seven respectively.
- Each occurrence version preserves the expanded key set. All three identity
  fields agree with the source key on every row.
- All comparable selected fields agree across occurrence versions. Independent
  normalization found no nonempty unparsed year/month literals.

The independent aggregate SHA256 is:

`3157eb3e216c183e1f5a8dd10a908d500d8d322483e8c4745abf93579da16017`

**V01-R6 — accepted.** Version 1.0 has 57 columns; later versions have 66.
Its absent `associatedOccurrences` and `materialSampleID` fields remain
distinct from later present-but-blank fields. The candidate excludes absent
fields from equality counts rather than inventing equivalent empty values.

## Record and clinical units

**V01-R4 — accepted boundary; V01-R8 — downstream hold.** The actual rows use
`HumanObservation` for all three source categories. The
[Darwin Core definition][dwc] describes the observation process, not a patient.
No occurrence version populates `eventID`, `organismID` or `individualCount`.
`organismQuantity` is one throughout; that constant supplies no independent
person identity. Occurrence year and month are blank throughout, so temporal
agreement applies only to the original/service/expanded eAtlas tables.

The strongest remaining alternative is that an exact record chain still
contains duplicate reports, repeat people, unlinked specimens or changes in
release inclusion. The evidence cannot reject that alternative. The candidate
therefore correctly withholds independent event/person denominators and the
crosswalk for the separately report-declared 1,268 records.

## Material review finding and observed repair

**V01-R5 — major, resolved.** The initial malformed-source controls reused
actual occurrence rows despite the frozen protocol requiring invented values.
They emitted no clinical rows, but the protocol mismatch was real.

The repair keeps actual source projection separate and constructs two entirely
invented rows under the observed schema. Its wrong-hash fixture also uses an
invented archive. The initial code/output identities and finding remain in
[execution.json](../v01/execution.json).

Independent replay under the existing frozen Python 3.15.2 environment passed
the actual projection, invented positive fixture and all six rejection classes:
duplicate key, wrong width, conflicting schema, external XML, unexpected member
and wrong hash. The replay output exactly equals the repaired qualification:

`ce73a5d6466592772da21cd014b6320d8befae6746e15824992927949b97363a`

The accepted qualifier SHA256 is:

`9c3141c819e8748d131e02e89e02be59e25e6d96a0ed2a8271f1589df3ded6db`

## Rights, disclosure and decision impact

**V01-R7 — accepted within scope.** The inspected eAtlas catalogue retains
its CC BY 3.0 Australia link and attribution, metadata and privacy conditions.
CSIRO EML separately states CC BY-NC 4.0. The new candidate contains code,
source identities and aggregate qualifications. It contains no source-record
keys, stable row fingerprints, clinical narratives or individual identity rows.
Originals remain outside Git; wider publication retains its own review boundary.

The control finding was resolved through an actual repair and recheck. Source
recovery and record linkage can be received while workbook, event/person and
clinical inference claims remain limited. No scientific admission follows from
this review.

[dwc]: https://dwc.tdwg.org/list/#dwc_HumanObservation

## Narrow native-gate amendment

The installed native hook subsequently failed before the full suite. Gitleaks
reported `generic-api-key` in the invented-fixture assignment beside the static
Darwin Core record-type literal. The original failed log is retained with
SHA-256
`4a6ee9acd8a35b4ce87fca17cbec38a89361c372168e9845107aac37b4b72c5c`.
The original review JSON and Markdown are preserved privately at their prior
identities in the amended JSON receipt.

The exact repair renames the fixture loop variable to `synthetic_id` and keeps
the explicit field assignments and public record-type literal. Complete AST
comparison found only this bound-variable substitution; the remaining textual
change is formatting. There is no credential or source-record value in these
entirely invented fixture rows. No scanner rule, ignore, threshold or allowlist
was changed.

The current qualifier is
`fca86b717b195cdca2105c8fd1f62fcd933a7eb71fb0fe477e79da865692681f`.
The current execution receipt is
`1cbad94e197f6f2c39fe2864a50ad43e4deb546c5d3438d4c4e899f997d78ffb`.
An independent Python 3.15.2 replay passed the actual source projection and all
six invented negative controls. Its output remains exactly
`ce73a5d6466592772da21cd014b6320d8befae6746e15824992927949b97363a`.

The reviewer also ran the unchanged Gitleaks 8.30.1 binary on that exact file.
It exited zero with an empty report, whose SHA-256 is
`37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570`.
The four Presidio advisories in the failed staged candidate were independently
read at their recorded locations: each is a `bytes` field containing 139671
or 137849. The failed report has zero blocking Presidio findings. These are
metadata lengths, not contact fields; this is not a general anonymity claim.

**Accept the narrow naming repair.** All prior source and clinical decisions
remain unchanged. The initial native attempt remains failed, and the complete
installed-hook retry remains pending and required. A successful targeted scan
does not replace that retry. No source was reacquired for this amendment.
