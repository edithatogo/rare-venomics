# Acquisition, publication and admission reconciliation — 8 December 2026

## Decision

The reviewed preservation plan has executed **all 16 registered input
releases**.
The original three GEO archives remain verified; the completed addition contains
**26 source/reference payloads (32,569,524 bytes)** and **five fresh catalogue
tables (2,191,208 bytes)**. The existing catalogue adapter actually consumed the
December snapshot. The [latest publication
receipt](source-publication-attempt-3.json)
and [completed bounded
archive](../../../conductor/archive/t09_ready_source_preservation_20261208/index.md)
record the result. Full original-file acquisition across all 29 catalogue
accessions and scientific admission remain incomplete. Current-use
institutional determination is owner-confirmed and received; source evidence,
scientific QC, method implementation and N1 remain separate work.
The [machine receipt](receipt.json) binds the observations below to exact
artifacts and revisions; [Conductor](../../../conductor/dependencies.json)
remains the sole mutable milestone record.

## Initial observed acquisition and publication

Audited GitHub main: `652f78bdec2781545a9acdba6526ce3ab169d34e`,
[PR #149](https://github.com/edithatogo/rare-venomics/pull/149).
Actual [publication run
47860380862](https://github.com/edithatogo/rare-venomics/actions/runs/47860380862)
and independent immutable Hub read-back establish:

1. Source or output: GEO originals

   Actual completed scope: GSE97362, GSE116300 and GSE218186; all three original
   archives, 3,828,981,760 source bytes; release at
   `3e9eba78afc01860a424dda8032aa61b0c0c14f7`

2. Source or output: Synthetic T07 input

   Actual completed scope: 28 selected native synthetic files, receiving
   contract and notice; release at `431a10a62c9ccaf34fa268907efa54284218daff`

3. Source or output: CPIC history

   Actual completed scope: Two exact CC0 history/licence files and notice;
   release at `f0b716ea13225c37622028a948359acaba2f9bfc`

4. Source or output: Engineered lysosomal models

   Actual completed scope: 13 exact CC BY 4.0 workbooks and attribution; release
   at `7329bfc92115991525eae2517f412a5956bebe53`

5. Source or output: Catalogue and V01

   Actual completed scope: Original immutable catalogue and four V01 public
   metadata/aggregate objects verified for reuse; V01 is not clinical event data

6. Source or output: Current notices

   Actual completed scope: Exact-preimage replacement of the three registered
   notices, verified at `d942d13b421aa25b50903229aee1a19f8ecf4926`

7. Source or output: Engineering output

   Actual completed scope: 20 verified objects at
   `ae04195dbe4dd5c8cb8c751a98a3d88fd5b2c37b`; two passed checks, 164 held
   scientific cells, zero failed cells

The notice revision in the publication receipt is authoritative. All release
object counts include manifests, notices or provenance where applicable; they
are not independent cohort counts. The downloaded original and repeat ZIPs
match GitHub's published SHA-256 and pass CRC checks. Independent live read-back
checked 102 paths/sizes, all 89 small-object Git OIDs and 13 LFS objects. The
original publisher verified LFS SHA-256 against acquired bytes; the audit did
not download the bulk archives again.

The output execution status is **partial**, with `scientific_admission: false`.
Its successful transfer is a separate `published_verified` receipt. Preserve
the original interpretation's pre-publication state rather than rewrite it.
The repeat establishes `already_published_verified` for the same analysis ID.
No schedule-triggered run on this exact source revision was observed; the
schedule is configured, and repeated execution is proven idempotent.

## Fresh catalogue acquisition

[Catalogue run
47859547649](https://github.com/edithatogo/rare-venomics/actions/runs/47859547649)
completed 29/29 accessions and 114/114 requests with zero failed requests. Its
retained, hash-verified tables contain 2,532 series-assay membership rows,
2,465 distinct assay accessions and 4,514 file metadata rows. These are source
listings, not downloaded file counts or independent participant counts. This
December projection is now preserved at immutable Hub revision
`6e3e8d4b8cb9cfe1e1b0ea52f36db51bcdb36a8d`. Publication 47926345010 actually
received its four JSONL tables through the unchanged catalogue adapter; the
November snapshot/result is preserved. The original acquisition receipt still
reports publication and scientific admission false for its original attempt,
while the [later transfer receipt](source-publication-attempt-3.json)
independently
establishes publication. Scientific admission remains false.

The 29 accession dispositions are three registered original mirrors, 20
conditional source-linked selections, one unresolved legacy rights selection
(PXD003403), three pending direct-file qualifications, one conditional public
GEO array selection with controlled EGA material excluded, and one selected
metadata-only record. The 19 additional source groups are tracked separately.
New reviewed manifests are selections until their own actual transfer and
immutable read-back succeed.

## Received technical comparator and unchanged scientific holds

[PR #107](https://github.com/edithatogo/rare-venomics/pull/107) had already
passed
its native MethylAid comparator and strict checks on the candidate and receiving
main. The exact receiving runs are
[native
47523134598](https://github.com/edithatogo/rare-venomics/actions/runs/47523134598)
and [strict
47523134590](https://github.com/edithatogo/rare-venomics/actions/runs/47523134590).
The current test blob is unchanged. Its previously pending narrative is
superseded by the [received technical
record](../t07-methylaid-comparator-2026-12-05.md).
No unchanged native workload needs to be rerun just to correct its status.

There are still **257 held declarations, 84 review-scope exclusions and zero
scientifically admitted cohorts** across the 341-assay declaration ledger.
Actual assay/person/specimen/family mappings, native-control eligibility,
material overlap and age semantics, justified prospective sample policy,
cohort processing/QC and post-QC estimability remain unresolved. The owner has
confirmed the institutional determination for current use; that permission is
received in the [current-use record](institutional-current-use.json).
N1 is not frozen. The fixture's 89.5911% combined usable-M result still fails
the proposed 95% criterion; successful technical comparison does not validate
or lower that threshold. V01 event access/clinical QC and V02
animal/specimen/exposure linkage remain
separate; current-use institutional permission is owner-confirmed.

## Permissions and ownership

1. Required action: Reviewed GitHub changes

   Observed permission or missing requirement: Repository access exists;
   protected merge checks apply

   Owner and next action: Integrator stages a PR and receives actual installed
   native-hook replay, strict, privacy, dependency and coverage checks on the
   current-base tree

2. Required action: Selected public-source publication to the atlas

   Observed permission or missing requirement: Trusted Publisher OIDC has
   actually succeeded

   Owner and next action: Existing T09 workflow; no new static HF token, blanket
   owner-device or blanket author-consent requirement

3. Required action: Correct the canonical estate entry

   Observed permission or missing requirement: Connector direct commit and PR
   creation both denied; supported browser fallback has no signed-in session

   Owner and next action: Credential operator supplies a route with write access
   to `datasets/edithatogo/dataset-estate-registry`, or applies the [validated
   single-row correction](estate-row-correction.json); other 78 entries stay
   unchanged

4. Required action: Continue institutionally determined current use

   Observed permission or missing requirement: Owner explicitly confirmed on 8
   December 2026 that a determination exists and current use may continue

   Owner and next action: Received for current scope in the [owner
   confirmation](institutional-current-use.json) and [governance
   record](../../source-access-ethics.md); no new institutional permission
   request. Scientific admission still requires its exact source/QC/N1 evidence

5. Required action: Resolve assay/control/age/independence holds

   Observed permission or missing requirement: Missing source and scientific
   evidence, not API permission

   Owner and next action: T01 and T07 curate the exact selected cohorts and
   prospective policy; retain unresolved rows

6. Required action: Expand additional sources

   Observed permission or missing requirement: Exact file identity, byte pins
   and applicable source terms required

   Owner and next action: Existing source owners; PXD003403 legacy terms,
   controlled/gated sources and unknown file identities remain held only where
   relevant

The estate's current main remains `bc551011281caabca9cc2d6e37a72459d8367242`.
The prepared correction fixes the stale metadata-only status and old GitHub
origin. It passes the existing schema, preserves all 78 other rows and is
**unpublished**. This is the confirmed remaining write-access problem for the
selected work.
The atlas publisher's separate OIDC route continues to work.

## Verification and engineering N2

Exact audited main [Strict CI
47859547481](https://github.com/edithatogo/rare-venomics/actions/runs/47859547481)
passed all 34 checks, 302 harness tests and 84 publisher tests; changed-line
coverage was 1,075/1,117 (96.24%). The independent local pre-change strict
attempt failed because pinned native tools were missing and uv differed. Its
failure and receipt hash are retained in the machine record; neither that
attempt nor historical hosted success qualifies a new candidate. Use the
existing API-stage/native-hook replay lane for the new reviewed tree.

Engineering N2: the existing publisher, immutable input reception, two fixed
adapters and source-bound result interpretation form a verified bounded loop.
No new statistical method, independent human cohort, clinical result or journal
novelty follows. The complete held family and original failures are retained.
The new source-preservation batch extends the input inventory only; scientific
cells remain held. Full T09 archival waits for its actual estate acceptance;
T01/T07/V01/V02 scientific parents remain open.

## Owner confirmation of institutional determination

On 8 December 2026, the repository owner confirmed that an institutional
determination exists and instructed continuation with the current use.
The [attestation record](institutional-current-use.json) supersedes the earlier
unconfirmed institutional blocker for this scope. T01 and V01 institutional
prerequisites are received for current use. No decision identifier, institution
or inspection of a document is invented. Remaining source/identity, scientific
QC, estimability and N1 work continues independently.

## PR #150 receiving and source-publication attempt

[PR #150](https://github.com/edithatogo/rare-venomics/pull/150) merged as
`5ac224c0987388c6ce1d71807b1deba6973771b8` after the actual installed hook,
all 34 strict checks, privacy/dependency checks, Codecov patch and independent
review passed on the exact current-base tree. The [integration
receipt](pr150-integration.json) and [primary hook
receipt](pr150-native-hook.json) retain those identities. Exact receiving-main
[Strict CI
47917959550](https://github.com/edithatogo/rare-venomics/actions/runs/47917959550)
also passed all 34 checks, 302 harness tests and 85 publisher tests.

The subsequent [publication
47918835046](https://github.com/edithatogo/rare-venomics/actions/runs/47918835046)
honestly ended in failure: four of the five new source releases verified, while
the MDPI-hosted supplement download raised HTTPError. Its [unaltered attempt
summary](source-publication-attempt-1.json) records 23 of 24 source/reference
payloads and 30,105,658 of 31,385,912 bytes preserved.

1. Source release: Five additional lysosomal workbooks

   Actual first publication result: Published and all eight release objects
   verified

   Immutable Hub revision: `fbecec742ea103178a1bda566abd8ce4b357a4c2`

2. Source release: Cellosaurus reference projection

   Actual first publication result: Published and all four release objects
   verified

   Immutable Hub revision: `9c81180159a93a42dc0749e2fcbf900627a8de46`

3. Source release: Fifteen CPIC workbooks

   Actual first publication result: Published and all 18 release objects
   verified

   Immutable Hub revision: `8b5a7171c01bce155bcdcdfb62f2c034dd55fd6e`

4. Source release: Two VenomSeq sources

   Actual first publication result: Published and all five release objects
   verified

   Immutable Hub revision: `937a6e71a15171dfdda8f566bb8d8222b68649d8`

5. Source release: Original skin-study supplement ZIP

   Actual first publication result: HTTPError; no source payload or release
   commit

   Immutable Hub revision: None

6. Source release: Current acquisition notices

   Actual first publication result: Published and all five objects verified

   Immutable Hub revision: `13aff0eae005a01fecae14c74e51c922e16a2ed7`

The 20-object engineering bundle was separately verified at
`fcf0d57612c7ccace7d49e684cf672ad06d5ff01`: two passed checks, 164 held
scientific
cells, zero failed cells. Successful output publication does not make the
source-acquisition run successful. Its original inventory status complete
means traversal completed: it contained 12 verified releases and one unavailable
release. Actual immutable read-back corroborated 60 new/output objects.

The workflow preserved only the HTTPError class; a separate bounded diagnostic
observed HTTP 403 at the exact publisher source. The [source-recovery
record](skin-source-recovery.json)
identifies the official NCBI archive copy and verifies the same original ZIP
size/SHA256 and extracted-PDF checksum. No byte pin is loosened. At this first
attempt, the corrected locator still required hosted publication and immutable
read-back. Both subsequently passed in [attempt
2](source-publication-attempt-2.json);
the first failed attempt remains unchanged.

## Safe source-failure diagnostics

The actual failed release exposed a diagnostic gap: the pipeline retained the
HTTPError class but omitted its integer status. The bounded follow-up records
that status for future per-release and top-level HTTP failures, while preserving
failed outcomes and independent-release continuation. Exception text, response
bodies, headers and URL details remain excluded. The extended existing
regression failed before the fix and passed after it; 85 publisher tests pass,
and all five added executable lines and four condition outcomes are covered.
This changes future error receipts; it does not relabel the historical status.

## PR #151 integration and further ready preservation

[PR #151](https://github.com/edithatogo/rare-venomics/pull/151) merged as
`741b773b6de7b0410789f598b6a31629e555406c`, retaining the exact independently
reviewed tree. Its [integration receipt](pr151-integration.json) and
[installed native-hook receipt](pr151-native-hook.json) record all 34 hosted
checks, 302 harness tests, 85 publisher tests, 30 Rust debug and 30 release
tests, and 100% changed-line coverage. All protected checks and exact-head
Codex review passed. The integration receipt also records successful exact
receiving-main verification. Actual source publication is retained separately
in [attempt 2](source-publication-attempt-2.json).

The additional inventory review found two ready source workbooks and the fresh
metadata projection. The [PLOS acquisition
receipt](plos-supplements-acquisition.json)
records both original XLSX files, totalling 1,183,612 bytes, acquired through
the existing downloader from official PMC objects with unchanged prior SHA256
and size, matching provider MD5 and ZIP integrity checks. The original PLOS
redirect attempts remain recorded; no redirect policy or source-byte pin was
weakened. The [catalogue preparation
receipt](catalogue-refresh-preparation.json)
retains all five already acquired factual outputs (2,191,208 bytes) and their
original receipt unchanged. The fixed catalogue adapter now selects the
December snapshot; the original November registration/result is preserved.

These source registrations and the new current-notice release bring the plan
to 16 input registrations. The additional original/reference selection is
26 payloads, 32,569,524 bytes, with the five metadata tables counted separately.
Preparation/acquisition is not immutable publication; each release requires
its actual hosted transfer and read-back. The same two bounded adapters and
164 held scientific cells remain. Historical current-notice releases are
verified at their immutable revisions so updated notices cannot invalidate
repeat checks.

The [SEARCH selector review](pride-search-selector-review.json) reproduces
the exact original PRIDE file-list digest and recovers its unique SEARCH
entry. The existing public receipt deliberately withholds a basename
containing personal-name and run/sample tokens. The source is identified;
a public source-selection and provenance route preserving that omission
still needs qualification. No new SEARCH payload was downloaded or published,
and this is not missing institutional permission or unresolved PXD041548
licensing. The two PLOS supplements remain independently eligible.

## Next concrete scientific admission work

The highest-value next admission increment remains GSE97362 discovery and the
same-platform GSE116300 candidate replication. Reuse the existing
[molecular decision](../t01-molecular-decision.md),
[identity/covariate receipt](../t01-identity-covariates-2026-11-23.md),
[collection-age
reconciliation](../t01-discovery-age-reconciliation-2026-11-29.json)
and [QC admission handoff](../t02-qc-admission-handoff-2026-12-05.md).
Resolve the material blood-collection-age and control-age definitions,
participant/specimen/family and control-overlap evidence, then justify the
prospective HM450 sample policy using the already received technical
comparators. Run actual selected-cohort QC and post-QC rank/estimability
checks on its qualified workload route before receiving admission and freezing
the exact N1 question, covariates, feature families and replication boundary.
The institutional prerequisite is received. Source evidence, scientific
choices and their actual execution cannot be supplied by another permission
request or by repeating unchanged synthetic tests.

## PR #151 actual receiving publication — 24 of 24 complete

Receiving main `741b773` passed all 34 strict checks in run 47923076251.
The subsequent [publication
47924139249](https://github.com/edithatogo/rare-venomics/actions/runs/47924139249)
succeeded. The [verified receipt](source-publication-attempt-2.json) records
all 13 registered releases as remote-verified, zero unavailable, and the full
selected five-source batch: **24 payloads, 31,385,912 bytes**.

The skin ZIP and three release records are verified at
`9346f07e4de0d10c47dbc644dcb8d06325a7eb35`. Its original 1,280,254-byte identity
and SHA256 remain unchanged. The 20-object output at
`8da041ad8c5b701b00dd355f164f8efdd2c2ac44` records two passed cells, 164 held
and zero failed, with scientific admission false. Independent live read-back
checked all 24 new/output paths and sizes, 23 Git object identities and the
ZIP's LFS metadata against the publisher receipt. The original failed
23/24 attempt remains unchanged. The further PLOS/catalogue refinement was
pending at this point and subsequently passed its own publication and immutable
read-back in [attempt 3](source-publication-attempt-3.json).

## Final receiving — all 16 registered releases verified

[PR #152](https://github.com/edithatogo/rare-venomics/pull/152) merged as
`5c06148becc0e27fd0c9b197b2c9d9045afef865`. Its
[integration and receiving-main receipt](pr152-integration.json) and
[installed native-hook receipt](pr152-native-hook.json) retain the exact
current-base qualification and protected merge. All34 receiving-main checks
passed in run 47925521343 before publication.

[Publication
47926345010](https://github.com/edithatogo/rare-venomics/actions/runs/47926345010)
succeeded with **16 remote-verified input releases, zero unavailable and zero
failed**. Historical reuse inputs verify at their declared earlier revisions.
The [complete receiving receipt](source-publication-attempt-3.json) retains
primary artifact SHA256, per-release hashes and actual consumer results.

1. Newly completed release: PLOS supporting workbooks

   Immutable Hub revision: `13a5cdc3876e59ce73ab02e351d333fdcad2cdcd`

   Verified envelope objects: 5

   Source payload scope: 2 workbooks, 1,183,612 bytes

2. Newly completed release: December catalogue refresh

   Immutable Hub revision: `6e3e8d4b8cb9cfe1e1b0ea52f36db51bcdb36a8d`

   Verified envelope objects: 9

   Source payload scope: 5 factual tables, 2,191,208 bytes

3. Newly completed release: Current reconciliation notices

   Immutable Hub revision: `0eaf8414cd5a21ae54c6e8a647c97a68b9867195`

   Verified envelope objects: 5

   Source payload scope: 3 exact-preimage notice replacements plus generated
   records

4. Newly completed release: Engineering/reference output

   Immutable Hub revision: `a01119a876ea86f4158726eabb7b85abea93fc13`

   Verified envelope objects: 20

   Source payload scope: 2 passed checks, 164 held scientific cells, 0 failed

The actual catalogue consumer used the December snapshot and reported 29
datasets, 2,532 assay memberships, 4,514 file metadata rows and 114 request
records. The output's execution_status remains partial and scientific_admission
false. Its complete analysis identity is
`05922df43caae998aed6c1db9c0c4c79000d65d595247b5c13df19b37cbf16a5`.

Independent immutable read-back verified 39 new or updated objects: 37 Git
object identities and 2 LFS flags/sizes, with the publisher's acquired-byte
SHA256 checks retained. The complete latest Hub tree has 219 files. Earlier
source/output objects are preserved; existing changes are the three reviewed
notices and exact LFS tracking entries for the two new PLOS workbooks.

Engineering N2: the existing source publisher and two fixed adapters now
receive the completed ready source selection and refreshed factual metadata.
This closes the selected storage/receiving work, while preserving source
failures, the complete held scientific family and earlier results. It does
not supply a new statistical method, clinical finding, independent cohort or
journal novelty. The [bounded increment is
archived](../../../conductor/archive/t09_ready_source_preservation_20261208/index.md).
Full T09 remains open for the denied estate correction and actual observation
of the configured scheduled trigger; scientific parent tracks and N1 remain
open.
