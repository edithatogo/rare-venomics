# V01 source and timing follow-up

**11 December 2026.** The completed 116-patient relative-admission analysis and
14-pair Bothrops pilot remain unchanged. This follow-up qualifies additional
source structure and corrects Australian administrative definitions.

## eAtlas: source records and uncertainty in timing

The expanded archive has 1,081 source records: 1,013 labelled sting, 61 specimen
and seven salp. All 265 historical service keys occur in the expanded version;
the additional 816 keys are not independently established people or events.
Neither version is an independent cohort for pooling with the other.

An allowlist-only private audit was frozen before execution. A separately frozen
amendment recognises English month names; both original protocols and executable
source snapshots are retained here. No narrative, coordinate, person linkage or
clinical-effect analysis was performed. The reduced
[aggregate projection](eatlas-aggregate-projection.json) is the publication
candidate; detailed outputs and event sources remain private.

Among the 265 shared keys, event type, year, month, sex and access-code fields
agree. Fifteen day values and 122 clock values differ. Every changed day is
marked not exact in the expanded version; 117 clock differences are historical
blanks becoming zero clocks explicitly marked not exact. Source-key overlap
therefore does not establish identical values.

Among the 1,013 sting records, date precision is negative in 421 and blank in
592; time precision is negative in 712 and blank in 301. No affirmative exact
flags occur. There are 699 zero clocks, including 40 with blank precision.
Blank precision remains unknown. A zero clock cannot be treated as confirmed
midnight. Calendar syntax is valid after the month-name amendment, which does
not establish precise event timing.

The historical catalogue currently points to the expanded 2018 archive. Its
contents do not recover `eAtlas_extract_event_20171018.xlsx`. The separate
historical-workbook hold remains; it does not block this already acquired
public-subset structural audit. The source also describes unreleased material
outside the public subset. No access or publication authority is inferred for it.

## Australian aggregate definitions

The [administrative-unit addendum](administrative-unit-addendum.md) and
[published Table 8 projection](aihw-table8-published-cells.json) distinguish:

- AIHW estimated index injury hospitalisation cases, with transfer-in and
  specified nonacute/statistical/rehabilitation exclusions, from raw separations
  and unique people.
- AVIP's reported acute-care public-hospital cases, excluding transfer
  separations, while retaining inconsistent diagnosis/external-cause wording in
  the source article.
- The workbook's 2,173 toxic-effect cases within the venomous external-cause
  category, and webpage Table 8's 2,292 T63 cases across all report-scope
  animal-contact external causes. Their different selectors prevent assigning
  the 119 difference to an invented error or subgroup.
- The remaining narrative/table disagreements: 2,293 versus 2,292, and 2,867
  versus the workbook's 2,887. No silent source correction is made.

The frozen first results remain an exact account of their selected published
cells. This addendum supplies the more precise interpretation for subsequent
use; it does not alter those cells, fit an antivenom effect or merge sources.

## Rights, reproduction and limits

The exact [accompanying metadata](expanded-accompanying-metadata.txt) is supplied
with the aggregate projection, including its full required acknowledgment,
disclaimer, privacy and no-direct-marketing conditions. It retains the source's
original encoding and bytes. The historical catalogue XML is an original metadata snapshot. The expanded
catalogue is an explicitly derived scientific JSON projection omitting its
geographic geometry, contact and service metadata, with original source hash
and exact supplied metadata retained. Neither is original historical
clinical-workbook bytes.

For a private replay, place the pinned originals and these protocol/script
snapshots together in a new directory outside the repository, then execute
`eatlas_structured_qc_amendment_1.py`. It verifies source, protocol and CSV-member
hashes before reading only the frozen field allowlist. Retain its detailed
output privately; it is not the approved public projection. The original
unamended script/protocol document the earlier month-classification attempt.

[Source evidence](source-evidence.json) records obtainable versions and remaining
access failures. Newer AIHW workbooks and the old report PDF returned 403 through
ordinary HTTPS; no author contact or access-control workaround was used.
