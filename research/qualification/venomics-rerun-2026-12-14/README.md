# Frozen venomics execution requalification — 14 December 2026

This is a retrospective engineering requalification of the existing frozen
first-results and VIT workflows. It preserves their original scientific
protocols, dates, prior-knowledge statements, input selections, independent
reviews, full result families and published results. It does not create a new
N1, a new biological result, a new novelty claim or a new clinical admission.

## Observed problem and scope

PR [259](https://github.com/edithatogo/rare-venomics/pull/259) recorded failures
on its receiving main `b6055f7859db813c95a4f132f7688c3418b8bdf8`.
The first-results run [49123001812](https://github.com/edithatogo/rare-venomics/actions/runs/49123001812)
and VIT run [49123001816](https://github.com/edithatogo/rare-venomics/actions/runs/49123001816)
passed their exact-current-main Strict prerequisites and then rejected their
execution bindings before acquisition. Both retained artifacts contain only
successful gate receipts; the job logs establish the execution rejection.
No scientific rerun result was produced by those attempts.

At the reviewed baseline `d7aa49126004b4923cb9938175731fd422752b6d`, each
freeze has four mismatches: its workflow, the publisher module, the publisher
project declaration and its dependency lock. The publisher mismatch predates
PR259. PR259 changes the workflow's uv pin from 0.13.13 to 0.13.15. Subsequent
PR264 changes httpx2/httpcore2 from 2.16.2 to 2.18.1, so qualification must
include that transport change as well. The complete publisher changes are
literal source-URL additions; its function/class bodies and public immutable
download path are unchanged. The independent [dependency review](dependency-review.json)
and its detailed evidence retain these findings and their limits.

Both actual freeze readers rejected that baseline under Python 3.15.2, while
all 66 existing venom runner/numerical tests passed. Those tests used invented
freeze fixtures and did not check the actual repository qualification. The
new integration test closes that gap in normal Strict discovery.

## Fixed acceptance boundary

`execution-bindings.json` is the single repository-owned, dated supplement.
The helper fixes each lane's original freeze digest and the digest of its
original execution inventory. It checks every original code/evidence entry.
Only an exact finite set of execution and runner-test changes may differ:
the already changed transport/environment files, the reviewed launchers,
the lane workflow and its runner tests. Their recorded before hashes must
equal the original freeze; their after hashes must equal the actual checkout.
Missing, extra, stale, cross-lane or scientific changes fail closed. The
scientific consumer tests and numerical code stay on their original pins.

The supplement also binds the new helper, its mutation/integration tests,
this explanation, the dependency review and the independent panel record.
The panel record binds the exact candidate code. The fixed original execution
inventory independently anchors every expected scientific output; changing
both an output and its supplemental hash cannot redefine the accepted result.
There is no selectable addendum, generic override, remote command, wildcard
or fallback to whatever hash happens to be current. Protected reviewed main
is the source trust root. The supplement does not hash itself; its actual
digest is recorded in each new qualification and execution receipt.

The trusted workflows keep the original repository/main restrictions,
read-only permissions, exact-current-main Strict prerequisite, immutable HF
source revision, full input size/hash checks, fixed consumers, disclosure
boundaries and aggregate-only artifact upload. The same 20 first-results
inputs and three VIT inputs must pass actual current-runtime readback.
No source-provided script is executed. A separate sanitized qualification
receipt is retained even if rejection occurs before input acquisition.

## Historical oracle and receiving criteria

- **Lane:** First-results

  **Original accepted source:** `17750903c36273f475dd6110828d04b346dcd98e`

  **Original successful run:**
  [48696921838](https://github.com/edithatogo/rare-venomics/actions/runs/48696921838)

  **Required scientific outputs:** V01 JSON, Bothrops JSON, T06 receipt, full
  response CSV, full exclusion CSV

- **Lane:** VIT

  **Original accepted source:** `768335fe6474e935ce1ab3e185dafd4bc4c64a6f`

  **Original successful run:**
  [48780946213](https://github.com/edithatogo/rare-venomics/actions/runs/48780946213)

  **Required scientific outputs:** Receipt, full 18,487-feature response CSV,
  empty exclusion CSV

All eight committed payloads were independently compared with the original
run archives, GitHub artifact sizes/digests and ZIP CRCs. CSV gzip containers
are decoded solely to recover the original scientific bytes. Each new output
must match the original uncompressed size and SHA256 exactly. There is no
rounding, field removal, result selection, normalization or relaxed scientific
tolerance. Outer execution timing, source/run identity and qualification
metadata are separate and may differ. A scientific difference is a retained
failure, not a reason to rewrite the oracle or the old result.

Implementation acceptance and successful scientific replay are separate.
The receiving criteria are: actual independent candidate review, the installed
native hook on the exact current-base merge tree, all app-bound required
checks, protected merge, verified receiving-main blobs and Strict, then both
real main-only workflows passing the complete immutable-input and historical
output comparisons. The PR and CI records retain the actual run IDs and final
receiving observations; this document does not pre-claim those future outcomes.

## Ownership and unchanged historical scope

`WP-VENOMICS-RERUN-01` owns this bounded repair. Only the two workflow
reservations and the temporary handoff edit to `WP-ASSURANCE-01.json` transfer
from Assurance. PR271 and all its other reservations remain with its existing
integrator. The two original scientific packages remain received, and
`conductor/dependencies.json` stays unchanged: historical result completion
does not become a fresh scientific admission through this repair.

Original HF outputs remain authoritative and are not replaced by identical
rerun bytes. No additional clinical linkage, new experiment, toxin activity
analysis, participant-labelled public export, third-party communication or
new paid execution is part of this package.
