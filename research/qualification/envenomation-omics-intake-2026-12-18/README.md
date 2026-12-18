# Envenomation omics intake qualification

The owner requested addition of the attached source inventory to the
rare-venomics Hugging Face archive through GitHub. This package receives a
dated 18-source inventory and two exact published clinical protein-table
supplements through the existing trusted publisher.

## Scope and ownership

Current-main source at preparation:
`d2ebb02f5ca976fc031a822063255a2d9ccc7ff2`. The isolated candidate was
subsequently fast-forwarded to current main
`ff6a31d4895f9b4db234b375a20c4076c3a0dd44`.
The target is `edithatogo/rare-omics-atlas`, the retained Hub dataset identifier.
Account collection discovery found no separately named rare-venomics Collection
object; this task follows the repository's established source-archive route.

Root integrates this bounded release. Two separate source-review agents checked
clinical/ex-vivo and adjacent sources; a third audited repository reuse and
deduplication. These are actual agent checks, not human peer review.
Final independent candidate review is retained alongside this record.

The pending Searchright catalogue work in PR #389 is preserved. Its
`publisher.py` changes concern source identity and runtime-output receiving;
this candidate adds only two disjoint exact source-URL allowlist entries.
No workflow, scheduler, scientific adapter or Searchright configuration changes
are included. Publisher changes are integrated serially by root on an isolated
branch. Existing source releases, source holds and all milestone states remain
unchanged.

## Evidence and acceptance

The release's `sources.json` and `acquisition.json` contain primary evidence,
rights, exact bytes, source population and existing-archive references.
Both new supplements were fetched with verified TLS and opened as valid ZIPs
containing valid XLSX workbooks. The complete ZIP bytes are preserved.

The first full local baseline failed because native tools/cache were initially
missing and the shared workspace exhausted its disk. `baseline.json` retains
that outcome. Missing local execution is not a successful gate. The repository's
authorised API-staging route must replay the installed native hook on the exact
current-base merge tree and pass full hosted checks before protected merge.

Required acceptance is: all 18 records represented once; three clinical sources
correctly identified; two new original ZIPs correctly pinned; three existing
objects referenced without duplication; fourteen source-only records not
misrepresented as mirrored data; empty scientific consumer list; existing
publication and privacy controls preserved; actual current-base hosted and
receiving-main checks; and exact immutable Hub readback.

The source inventory is not an exhaustive search or a completed scientific
analysis. Publication records stored by the existing pipeline establish final
delivery. Parent source and scientific tracks remain at their current state.

## Candidate verification

All 125 publisher tests passed using the locked Python 3.15.2 environment and
a temporary filesystem with sufficient space for the existing 2 GB reserve.
The original insufficient-space outcome is retained in `validation.json`.
Both a cached and a fresh network publisher dry-run verified all nine release
objects. The network attempt fetched the two exact versioned PMC objects with
verified TLS and no redirects; both match the independently acquired originals.

`local-full-verification.json` retains the subsequent full-verifier attempt.
Pinned native tools passed their version checks, but Rust compilation was killed
by SIGKILL. The full local run was interrupted and remains unqualified.
The authorised API-staging route therefore requires the actual installed-hook
replay and all protected hosted checks before merge; no gate is relaxed.

N0-N3 scientific novelty, design, result and submission checks are not applicable
to source preservation alone. No scientific hypothesis, cohort, contrast, result
or manuscript acceptance is asserted by this release.
