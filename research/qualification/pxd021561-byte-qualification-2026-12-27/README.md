# PXD021561 fixed deposit byte qualification

## Scope and source closure

This T09 increment prepares a bounded observation of the 34 objects listed in
the reviewed current public PRIDE deposit. The source catalogue classifies
PXD021561 as nonhuman snake venom. Its current project declaration identifies
Bothrops alcatraz, taxon 320549, and Creative Commons Public Domain (CC0).
The [project declaration][project] is bound in the contract.

The [project file API][files] contains 32 indexed objects, declaring
5,325,685,220 bytes. The explicit [MD5 inventory][checksums] and
[public directory][directory] contain the same 34 names. Their sizes agree
for all 32 indexed objects. The two additional objects are README.txt, declared
as 4,466 bytes, and checksum.txt, declared as 3,896 bytes. The complete selected
total is 5,325,693,582 bytes.

[contract.json](contract.json) binds every opaque object, name digest, size,
explicit MD5 value and source role. Its five roles remain distinct:

- 21 original RAW objects.
- Nine original SEARCH objects.
- One indexed metadata workbook.
- One community metadata SDRF.
- Two provider manifests.

The largest selected object is 530,636,432 bytes. The contract assigns whole
objects deterministically: descending declared size, then opaque ID, always
placing the next object in the lower-total group and breaking ties toward
group-01. Group-01 contains 23 objects and 2,597,537,052 bytes.
Group-02 contains 11 objects and 2,728,156,530 bytes. Both remain below the
existing decimal 4 GB per-release convention. This qualification neither
creates a release nor splits an original object.

## Representation and checksum boundary

The source references in the contract are hashes of connector-returned metadata
text. They are not HTTP wire-body receipts or verified original-byte identities.
The README text returned by the connector is 4,465 bytes, one byte shorter than
its declared original. The deposited checksum text is likewise one byte shorter
than its declared original. Neither normalized representation qualifies a file.

The dedicated provider inventory explicitly labels its MD5 column. Its 34
name, MD5 and size entries form the receiving contract. The older deposited
checksum.txt contains unlabelled checksum strings; this increment does not infer
their algorithm or use them to relabel the native metadata projections.

The historical README uses a spaced workbook name. The current indexed,
directory and explicit MD5 inventories agree on the current name without
spaces.
That source discrepancy remains documented; the fixed current inventory binds
the requested object.

Fresh native project and file responses retain actual response sizes and
SHA-256 hashes. Before requesting originals, the receiver verifies the current
project accession, exact CC0 declaration and organism record, together with
every indexed file's memberships, basename, size, category, checksum literal and
sorted provider locations. Those identity fields must match the contract.
Mutable download counters are excluded from the selected identity projection;
their complete current representation remains bound by the actual response
hashes and native projection hashes.

The receiver then obtains the fixed HTTPS MD5 metadata endpoint, requires its
explicit header and exact unique 34-object membership, and compares every size
and declared MD5 before requesting any original. Redirects, alternate origins,
changed declarations, omitted members and additional members fail closed.

The dated [provider census](provider-census-2026-12-27.json) records the four
reviewed MD5 denominators, response representation hashes and unresolved
companion routes. It adds successor evidence without changing earlier records.

## Existing hosted route

After independent receiving on current main, use the existing **Reusable
Discovery Intake** workflow and select only the new
`qualify_pxd021561_bytes` payload option. Its default is false, and it is absent
from reusable-call inputs. The metadata-only option retains its own meaning.
Selecting both PXD payload options fails before native or payload execution.

This is the eleventh manual workflow input. Current github.com Actions supports
25 inputs, as documented in the [official changelog][input-limit] and
[workflow syntax][workflow-syntax]. The previous ten-input limit does not
require a new workflow or reuse of an unrelated flag.

The existing Bronze metadata job retains its literal 55-minute ceiling, current
main check, read-only token, pinned native toolchain and exclusive receipt
artifact. Its seven-source native registry is unchanged. The new option calls
the existing Python reader and acquisition transport after native checkpoint
verification and before outer temporary-work cleanup. It adds no publisher.

## Finite receiving limits and outcomes

The new contract has its own fixed limits:

- 900 seconds for qualification, including source validation and MD5 metadata.
- At most 420 seconds for each group and each original observation.
- 60 seconds and 16,384 bytes for the explicit MD5 metadata response.
- At most one retry per metadata or original request.
- One temporary original at a time, bounded by 530,636,432 bytes.
- The declared object size plus a 2,000,000,000-byte free disk reserve.

Real Linux timers interrupt blocking transfers and hash reads. Each group uses
the remaining total budget, so its time allowance cannot extend the complete
qualification. Slow transport produces retained partial or held outcomes; no
budget is waived. Retry observations include earlier received bytes even when
the temporary prefix is deleted before retry. Group byte totals describe
selected originals; bytes transferred again are reported separately.

The receipt adds `pxd021561_qualification`. Failed source validation leaves both
groups held without original attempts. Once source selection succeeds, each
group receives independent object, size, comparison and cleanup outcomes.
A failed first group preserves the second group's observations within the
remaining budget. A group qualifies only when all its selected originals,
including metadata companions, qualify.

Each completed original observation records SHA-256 and an explicit MD5
comparison.
The receiver does not unpack or interpret its contents. Existing temporary
paths are not overwritten or attributed to this run. Cleanup failure keeps the
affected object failed and blocks later reuse of the occupied path. The outer
owned-work cleanup removes raw responses, native output, build files and any
remaining originals. Only the bounded receipt is uploaded.

The optional command succeeds only when native metadata enumeration succeeds
and both groups qualify. The original PXD016503 contracts, qualification
functions, object maximum, native scope and 55-minute job ceiling are unchanged.

## Receiving and preservation boundary

The contribution is based on PR #512 revision
`e22e10ad58268dbad016dc79e63368d1e3c35067`. It remains separate from that PR's
receiving. [source-review.json](source-review.json) binds the authored source,
workflow, tests and contract. Twenty focused regression tests are authored in
addition to the existing 55. No tests or original observations have been run for
this contribution.

The active T09 integrator must receive the contribution serially, reserve its
new qualification directory and refresh current package pins without rewriting
historical receipts. Independent source review, installed native-hook replay,
applicable hosted gates and receiving-main verification precede the manual
original observation.

Successful qualification provides observed identities for this exact deposit
selection. It does not establish complete study submission, content review,
disclosure approval, public retention or scientific admission. All publication
and whole-source-backup flags remain false. A later preservation operation must
use the existing publisher, exact reviewed release manifests and immutable
remote readback. Issue #398 and `T09.complete_dataset_backup` remain open.

[input-limit]:
  https://github.blog/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/
[workflow-syntax]:
  https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
[project]:
  https://www.ebi.ac.uk/pride/ws/archive/v3/projects/PXD021561
[files]:
  https://www.ebi.ac.uk/pride/ws/archive/v3/projects/PXD021561/files/all
[checksums]:
  https://www.ebi.ac.uk/pride/ws/archive/v3/files/checksum/PXD021561
[directory]:
  https://ftp.pride.ebi.ac.uk/pride/data/archive/2021/01/PXD021561/
