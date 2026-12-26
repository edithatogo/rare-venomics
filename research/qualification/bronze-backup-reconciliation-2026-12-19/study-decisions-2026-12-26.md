# Bronze file decisions on 26 December 2026

The [coverage register][coverage] retains 18 distinct source records from
[issue 398][issue]. The [new manifest][manifest] selects 23 originals
totalling 2,345,611 bytes. It includes three administrative indexes and one
[attribution notice][notice]. Eight earlier approved supplements remain
in their original releases. This review has no scientific consumers.

## Current public files

The [first run][initial] covered 17 batches. It failed after matching
119 of 252 paths. The [initial record][first] preserves
133 failed checks and 0 paths without
a valid receipt. The [interrupted recovery][recovery] supplied 85 valid
receipts before main changed. The [checkpoint][partial] accounts for
15 failed jobs and 59 cancellations. The [next run][followup] added
10 matches before a second change to main. One network error, eight
failed jobs without receipts and 55 cancellations remained. The
[final run][study] covered those 64 jobs. Recovery checked 159 paths,
including 26 files with a previous match and an
outstanding document review. Count each path once.

The last 64 jobs required [two attempts][study]. The first completed
63 checks. After a remote disconnect in r112, the second returned
one new result. The attempt listing also carried 63 prior successful
jobs with their original runner, steps and times, plus the plan.
Three queued rows for r112 had no assigned runner, completion or
conclusion. They do not establish execution. Only [the completed
retry][r112] had a runner and a matching second receipt. The
[combined receipt][measure] records the mapping and retains the
failure. None of the repeated API rows adds a measurement.

[PR 487][handoff] changed the receiving parent after verification.
The study run and its source ledger retain the [measured revision][measured].
All 17 input and workflow files checked across the parent change were
byte-identical. No later run is attributed to the new parent.

The [combined receipt][measure] links all 252 matches to their original
or recovery job, artifact, locator digest, observed SHA-256 and size.
The additional check covers all 26 documents and both ZIP directories.
It distinguishes empty contact fields from populated ones.
The [file ledger][files] records the applicable terms and decision
for each path. Matching a content digest does not merge two paths.

| Scope | Matched | Observed bytes | Selected | Linked only |
| --- | ---: | ---: | ---: | ---: |
| MTBLS9306 | 70 | 6,383,401,400 | 7 | 63 |
| MTBLS5430 | 178 | 51,492,653,451 | 13 | 165 |
| Article files | 4 | 9,755,582 | 3 | 1 |
| Total | 252 | 57,885,810,433 | 23 | 229 |

Counting each of the 246 distinct digests once gives
57,328,230,449 bytes. In MTBLS9306, 70 paths have 64 distinct digests.
Two appear twice and two appear three times. The six additional
occurrences account for 557,579,984 bytes. All of these repeats are
instrument files held at source. MTBLS5430 has 178 distinct provider
digests. Preserve all source paths, including those with identical bytes.

The two study rows cover the current data and metadata checksum lists.
They exclude 54 administrative and historical entries and the separately
published media. Provider SHA-256 covers 248 current paths. The four
article attachments also matched publisher and PMC MD5 declarations.
Two secondary size declarations differ. Neither overrides the matching
primary records. The earlier 47-media census includes correspondence.
Of that census, 36 entries remain outside the reviewed selection.

The [source policy review][ebi] distinguishes older EMBL-EBI terms from
article-specific [CC BY 4.0 terms][paper]. The declared study licence and
the separate terms for each publisher attachment are the basis for review.
The [historical terms][terms] around the first releases preserve owner
and third-party rights. The archive near revision 2 also records explicit
uploader duties. Provider modification dates for 246 files precede
that policy revision. A later catalogue date does not prove a new grant.

A clean marker screen alone cannot authorize a copy. The 224 instrument
files lack review of embedded operator identities and third-party notices.
The checks read the directories of 2 ZIP files. Neither archive
has a full member review. Investigation records and any other documents
without disclosure clearance stay source-linked.
The [18-record summary][status] separates earlier selections, additional
originals and declarations. Each entry identifies outstanding evidence.

## Other listings and exclusions

- Each of the first two clinical articles has one preserved ZIP. The
  [additional searches][relations] returned no further results in Figshare,
  Dryad or the DataCite dataset index for either publication DOI. Each
  service found its positive control. Direct Harvard Dataverse responses
  were unreadable as JSON. A general search in Zenodo missed two controls.
  Queries using the related identifier fields in Zenodo and in DataCite
  for DOI prefixes 10.5281 and 10.7910 found the expected control datasets.
  Neither article DOI returned a match. These indexes overlap. The searches
  cannot establish the total number of research files for either study.

- The [article terms review][relations] matched all 16 registered DOIs
  in Crossref. Twelve published versions carry CC BY 4.0, consistent with
  the PMC attribution label. PXD073641 has a CC BY-NC-ND 4.0 article
  and a separate project CC0 declaration. The taxonomy question remains.
  Three DOI records have no version-of-record licence in the response.
  Two source records lack a registered DOI. No article licence establishes
  permission for an independent deposit.
- The [publication links][relations] account for the 427 relationship
  rows returned for PMC6563188, PMC8618272 and PMC8473211, including both
  directions. Of those, 426 refer to biological entities. The remaining
  row cites a dataset from 2018. Its DataCite record gives a version link
  and no relation to the 2021 article DOI. None establishes that these
  publications have a separate original deposit. Each retains one
  previously verified supplement.
- The [held records][human] preserve 111 opaque declarations across two
  human listings. The 61 project entries have no declared native checksum.
  The two ENA aliases return the same 25 runs. All 50 size and MD5 pairs
  match the previous register, totalling 105,343,115,459 declared bytes.
  Neither alias returned a public ENA analysis record. This search covers
  only those aliases. No read or project file was downloaded. Both original
  research workbooks for PXD041548 are registered.
  The [third attachment][reply] belongs to an
  author comment. The two publisher table components have a separate scope.
- The [provider evidence][terms] confirms CC0 1.0 on both MassIVE project
  pages. Repeat tables agree on 19 and 8 declarations and 47,906,442,758
  bytes combined. Neither table declares checksums. One 4,625,825,721-byte
  item exceeds the reviewed 4 GB limit. No piecewise or oversized transfer
  was attempted. The [iProX comparison][paths] reconciles 33 file paths and
  categories across a transport scheme change. Both size and checksum
  evidence remain missing for those declarations.
- The [university repository][ucr] identifies the DOI 10.1021/pr101208f
  and marks its copy “acceso embargado”. The two secondary indexes use
  open-access labels. Neither supplies a specific licence to redistribute
  this article or its attachments. Keep the independent rights hold.
- Preserve project and article rights separately. The earlier
  [administrative review][prior] records the remaining count gaps,
  unmatched aliases, taxonomy discrepancy and unavailable companion.
  A public index query returned one hit for the positive control and
  zero for the companion alias. An empty result cannot resolve the prior
  access response. The article-linked project search for PMC13480627
  showed no exact project or project date to determine applicable terms.
  No study is classified as complete from its article or project listing.

## Reference and CPIC decisions

The [technical check][technical] compared two historical members in a
different public artifact (17368109714). GitHub lists that carrier for
expiry on 3 January 2027 at 13:38 UTC. The [receipt][member] binds the
two identities and technical resource table. This does not establish
current readback of the earlier private ZIP. Its GitHub copy has expired.

A check of 15,454 GitHub Actions artifact records on 26 December found
no other ZIP matching the original digest or byte count. It identified
the newer archive once by size and SHA-256. The single GitHub release
had no attached assets. This check covered public storage records only.

The reference job itself is identical on the measured revision and the
receiving parent. PR 486 added a Silver target and included it in the
strict condition. The gate steps and the registered Bronze job are
unchanged. The two comparisons retain their original run IDs and dates.

The [resource-specific checks][rights] found no permission covering both
historical editions or the exact derived members. Bioconductor's
[licensing guidance][bioc-code] addresses package code. Its [hosting
guidance][bioc-hub] describes how to supply large data through ExperimentHub.
The [contemporaneous guidance][technical-hub] separates hosted data from
package files. The [licensing reply][example] came from the person who
asked and closed the question. It points to the package licence without
granting permission for either remote resource. The original
[submission][submitted] and [resubmission][resubmitted] also describe the
package licence. Both predate the January 2022 data. Keep both public
holds.

DataCite metadata searches identified the known
later Zenodo licence in a control query. Quoted searches for the two
historical resources and the specific database export yielded no
corresponding licence. These limited searches cannot prove absence.

The [reference comparison][member] also records two metadata requests
per ExperimentHub resource. The address file at EH7317 is 8,013,256 bytes.
The later file with the same name at Zenodo is 8,000,665 bytes. The mask
at EH7319 is 1,873,124 bytes. The 2024 and 2026 mask files are 1,873,743
and 685,695 bytes. All four listed files differ in size from their
historical counterparts. This comparison concerns serialized bytes only.

The Zenodo file index found the later address and both later masks in
positive controls. An equal-length result for the older mask had a
different name. Neither the compressed nor the expanded database size
returned a record. Queries for the [database export][export] filenames
and release links produced no additional grant.

The [database check][database] confirmed the pinned compressed and expanded
CPIC export identities. The [aggregate receipt][export] records 24 COPY
sections, 587,922 rows, 0 email-like cells
and 1,241 populated administrative cells.
All five at signs occur outside the COPY rows. The export check counted
5 operator patterns and 0 email-like lines there.
A match can also occur inside a comment. The 1,155 publication
attributions and 86 migration actor cells account for all flagged
cells. All 86 migration labels matched known service names.
No SQL ran and no field values entered the receipt. These checks resolve
the specific indicators. They do not inspect all free text or confer
redistribution rights. A further conditional HEAD request asked for both
HTTP digests and enabled checksum mode. It confirmed the version, ETag
and size without supplying a digest. The SHA-256 observations are ours.

The [release author's reply][reply-db] explicitly discusses using and
extending database exports. The [May 2020 terms][may] and [June 2020
terms][june] bracketing that exchange specify CC0 for curated content.
The [2025 review][snapshot] confirms that a user may export a consistent
snapshot of the whole database. The [API documentation][api] provides
no additional licence in its OpenAPI information fields.

The [release manual history][manual-history] covers 26 revisions. From
August 2020 the manual linked to CPIC terms. In March 2026 the link
changed to ClinPGx. Pages 3 to 5 of the [database procedures][procedure]
describe public access, off-site copies and an open source software stack.
The CC0 declaration for that documentation does not identify the contents
of the live database export.
The [tagged npm metadata][package-db] declares CC0-1.0 for the software
package, as did version 1.18.0. The [npm documentation][npm-db] explains
that the private flag prevents publication through npm. It does not
withdraw that licence. The release script and build file do not identify
an additional licence for the separately distributed export.
The [licensing review][licence] distinguishes the curated data from
the evidence needed to republish the full mixed distribution.
The [component review][export] separates all 24 sections by purpose.
The 14 guideline and curation tables contain 516,935 rows. The two
reference tables contain 456 rows, the two bibliographic tables 1,205
and the six administrative and history tables 69,326. Counts agree
for seven technical schemas checked against 81 tagged migrations.
They cannot establish the origin of each field. The [citation
importer][citation-import] can obtain metadata from ClinPGx, which
has distinct terms. The [history writer][history-writer] records a
source and change message. A name or citation alone cannot establish a
third-party restriction. The remaining gap concerns coverage of the
complete live distribution, including history and imported material.
Keep the complete SQL file excluded until those terms are established.
The 32 dated workbooks and both 15-file scientific selections stay unchanged.

## Receiving the selection

The [trusted publisher][workflow] must receive the registered manifest on
the same main revision. Use its manual `hosted-archive` selection to check
the five fixed releases in one dispatch. Verify all 31 original-file
references in the registered and manual reports. Keep file checks, Hub
readback and unresolved whole-source scope separate. The new catalogue
receipt binds only changed registration inputs. It preserves the earlier
11 accessions, 20 file tuples and all historical reviews.

[coverage]: ../envenomation-archive-2026-12-18/coverage-2026-12-26.json
[issue]: https://github.com/edithatogo/rare-venomics/issues/398
[manifest]: ../../releases/2026-12-26-bronze-inventory/manifest.json
[notice]: ../../releases/2026-12-26-bronze-inventory/NOTICE.md
[initial]: https://github.com/edithatogo/rare-venomics/actions/runs/51887104092
[first]: study-attempt-2026-12-26.json
[recovery]: https://github.com/edithatogo/rare-venomics/actions/runs/51908937384
[partial]: study-checkpoint-2026-12-26.json
[followup]: https://github.com/edithatogo/rare-venomics/actions/runs/51930415568
[handoff]: https://github.com/edithatogo/rare-venomics/pull/487
[measured]: https://github.com/edithatogo/rare-venomics/commit/6fd9cca998ceb7980f2213c3b24b3c8580ebc39f
[r112]: https://github.com/edithatogo/rare-venomics/actions/runs/51932579042/job/160599770418
[study]: https://github.com/edithatogo/rare-venomics/actions/runs/51932579042
[technical-hub]: https://github.com/bioc/HubPub/blob/e33d5ec36faff8a0db786e409c092264c77de880/vignettes/CreateAHubPackage.Rmd#L264-L266
[example]: https://github.com/zwdzwd/sesame/issues/146#issuecomment-1924018713
[reply-db]: https://github.com/cpicpgx/cpic-data/issues/4#issuecomment-634773616
[may]: https://web.archive.org/web/20200511194435/https://cpicpgx.org/license/
[june]: https://web.archive.org/web/20200629044425/https://cpicpgx.org/license/
[measure]: source-file-measurements-2026-12-26.json
[files]: ../../releases/2026-12-26-bronze-inventory/study-files.json
[ebi]: metabolights-review-2026-12-26.json
[paper]: mouse-supplement-review-2026-12-26.json
[status]: ../../releases/2026-12-26-bronze-inventory/source-status.json
[relations]: publication-relationship-review-2026-12-26.json
[ucr]: https://hdl.handle.net/10669/29347
[human]: catalogue-disclosure-holds-2026-12-26.json
[reply]: article-correspondence-2026-12-26.json
[terms]: repository-terms-2026-12-26.json
[paths]: declaration-cross-check-2026-12-26.json
[prior]: administrative-review-2026-12-26.json
[technical]: https://github.com/edithatogo/rare-venomics/actions/runs/51911632364
[member]: reference-comparison-2026-12-26.json
[rights]: reference-provider-review-2026-12-26.json
[bioc-code]: https://github.com/Bioconductor/pkgrevdocs/blob/5fa367adfb27538c112a658932c6f9d72a89437c/pages/license-file.qmd#L21-L24
[bioc-hub]: https://github.com/Bioconductor/pkgrevdocs/blob/5fa367adfb27538c112a658932c6f9d72a89437c/pages/package-data.qmd#L21-L24
[database]: https://github.com/edithatogo/rare-venomics/actions/runs/51908945939
[export]: cpic-export-measurements-2026-12-26.json
[package-db]: https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/package.json#L9
[manual-history]: https://github.com/cpicpgx/cpic-data/wiki/Home/_history
[procedure]: https://github.com/cpicpgx/cpic-sop/blob/78217f94a2e116e8c3e90e32f07c63d06e79d3fc/CPIC%20Database%20SOP.pdf
[submitted]: https://github.com/Bioconductor/Contributions/issues/685#issuecomment-374752999
[resubmitted]: https://github.com/Bioconductor/Contributions/issues/716#issuecomment-378801473
[npm-db]: https://docs.npmjs.com/cli/v11/configuring-npm/package-json/
[citation-import]: https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/node/lookupPublication.js#L5-L25
[history-writer]: https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/java/org/cpicpgx/db/FileHistoryWriter.java#L76-L78
[licence]: cpic-rights-2026-12-26.json
[snapshot]: https://doi.org/10.1002/cpt.70005
[api]: https://api.cpicpgx.org/
[workflow]: ../../../.github/workflows/publish-hf.yml
