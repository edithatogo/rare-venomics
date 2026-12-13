# Complete source, report and care-pathway review

All **1,013 source-classified sting records and all 51 released fields** were
reviewed. The resulting private ledger contains 8,104 domain decisions with
exact source evidence, uncertainty, original decisions and adjudicated
corrections. A separate reviewer checked the source values against the original
CSV, inspected the distinct citation strings and full-context groups, and
reconstructed the aggregate counts. This is review of the released source,
not verification against original clinical records or a confirmed Irukandji
cohort.

## Records, supplied reports and possible overlap

The 1,010 populated citation fields contain 325 distinct nonempty strings.
Review identifies 284 specific supplied citation/message identities and 92
shared-report groups. Those identities refer to what the released source
cites; the underlying 284 reports were not all separately retrieved and
validated. Sixty-eight records have no resolved specific report identity,
including three without a citation. Generic notes, shared domains, curators,
dates and locations do not become invented report IDs.

The all-field comparison produces 639 distinct non-key contexts. Forty-nine
groups, containing 423 records, are indistinguishable on the released non-key
fields. They are **not labelled 423 duplicate patients or events**. Exact
repeated wording occurs in 71 groups; 416 records contain aggregate or
multicase wording. Five source records describe historical experimental
exposure contexts. These are observations about the source material; no new
experiment was performed.

The relationship ledger preserves three manually identified possible
record-overlap edges, one source-reported possible overlap with an unidentified
counterpart, two possible citation-equivalence edges and two unresolved
partial cross-references. Possible relationships remain unmerged. Known report
memberships and exact repeats are nested objects within one conservative
corpus-level possible-overlap block. Person and event identifiers stay null.
There is no defensible complete unique-person/event denominator in these
released records.

The extraction mapping retains all 861 nominated documents and both comment
fields from the same source record together. Its single-report intake view
does not erase the richer multiple-report associations. The reviewed mapping
and selection were unchanged by the later care-domain corrections.

## What reporting origin and care claims are supported

The table partitions the 1,013 source records within each domain. A supported
domain may still contain unresolved subsidiary attributes, which remain
explicit in the detailed ledger and [aggregate summary](source-care-summary.json).
The units are records and source assertions, not verified patients or episodes.

| Domain | Supported | Conflicting | Unresolvable | Not documented |
| --- | ---: | ---: | ---: | ---: |
| Available reporting-source layer | 959 | 0 | 52 | 2 |
| First actual reporter | 0 | 0 | 17 | 996 |
| First documented care contact/stage | 19 | 0 | 155 | 839 |
| Recorded transport/retrieval assertion | 149 | 0 | 15 | 849 |
| Explicit subsequent location/transport/care relation | 31 | 0 | 91 | 891 |
| Treatment assertion | 49 | 0 | 49 | 915 |
| Disposition/outcome assertion | 160 | 0 | 28 | 825 |
| Species attribution in the source | 975 | 1 | 2 | 35 |

Available source layers include media, research compilations, clinical
publications and explicitly described communications. Their labels may
overlap. A source citing a media report or clinical article does not establish
who first notified the event. **No record establishes the first actual
reporter.**

The 19 first documented stages are only the earliest supported stages in the
available source descriptions. **No record establishes first actual care** or
excludes an earlier unreported encounter. The 31 ordered relations include
locations and transport; they do not all establish care at each endpoint,
hospital-to-hospital transfer, or a complete pathway. A destination alone is
not a hospital, and a populated hospital field alone does not establish where
care began.

There are 162 nonblank hospital fields, 119 retrieval fields and 44 patrol
fields. These literal availability counts are separate from the semantic
results. A retrieval mention can be historical, reported, planned or otherwise
qualified; it is not automatically a completed transport. Patrol is a beach
characteristic. Treatment entries do not imply administration, benefit or
causal effect beyond their source wording. Outcome entries do not establish
complete recovery. Species-attribution support means that the source makes an
attribution, not that the culprit species has been confirmed.

## Review repairs and retained disagreement

The initial review covered 25 fields. The omitted 26 fields were then supplied
and fully reviewed before the clinical freeze; the initial pass is retained.
Independent review of the completed 51-field ledger identified six finding
classes. The original reviewer adjudicated them and analogous cases, producing
v2 with changes to 71 source records. All 21 completed v1 files remain
byte-for-byte preserved.

Eight first-care assertions changed from supported to unresolvable, reducing
the supported count from 27 to 19. Route destinations could not be promoted to
care sites, and family-applied treatment without timing did not establish an
initial intervention. Ordered movements were retained with narrower endpoint
types. Evidence bindings for supported medical-centre stages were corrected
to the source field that actually names the setting.

Thirty-eight domain decisions changed from not documented to unresolvable:
10 transport, nine treatment and 19 disposition/outcome decisions. Their cited
titles contain relevant material, but its patient assignment cannot be
resolved. Negative attribution in a shared title and a partial cross-reference
with a location discrepancy are now explicitly retained. No positive
individual treatment, movement, admission or recovery count was increased by
those title findings.

These source-care repairs are separate from the sweating annotations. They
changed no nominated document, annotation label, report membership or
dependence group. The clinical N1 explicitly records that independent
care-domain review was continuing; its frozen selection and results were not
tuned again. The [independent final source review](source-care-review.json)
binds the exact corrected ledger and aggregate bytes. Producer-level provisional
review flags remain unchanged in their original files; later acceptance is
recorded in the separate review receipts.

## Effort, limits and completed feasibility dispositions

The original source review recorded 1,273.508 seconds, with a separately
recorded 617.464-second correction interval. These elapsed agent-session
intervals include tool activity and are not per-record clinician effort.
Independent review has its own provenance. No human-workload saving is
estimated.

Resolving first actual reporter, first actual care, complete subsequent
pathways or unique people/events would require evidence not present in the
released rows: original notification and encounter records, explicit ordering,
and a defensible event/person crosswalk. The completed audit establishes which
assertions can be retained and which questions remain unidentifiable. It
does not manufacture answers from hospital/retrieval fields or silently limit
the parent issue to sweating. Native workbook properties and the report's
1,268-record release crosswalk remain distinct source-specific gaps; they do
not invalidate the completed analysis of the received CSVs.
