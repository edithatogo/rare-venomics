# Review of private readback and Bronze source accounting

Three independent reviewers accepted the corrected engineering changes for
receiving checks. All 18 complete source totals remain unknown. The two
historical reference members still require both a fresh private check and a
public rights decision.

The [review record](preservation-review-2026-12-27.json) identifies the two
staged trees, the files reviewed, the evidence and the six corrections. It
covers the candidate before attachment of this review and final package
handoff. All three reviewers rechecked their assigned scope after repairs.

## R05 · Private verification and completeness

An altered ZIP can contain both of the expected members. The
[private procedure](reference-members-README.md#private-readback) checks the
original archive before and after inspection, validates all 102 entries and
checks both selected members. The example now stops if either private path
variable is unset or empty. Synthetic tests also exercised checkout drift,
CI and cleanup. No reviewer had the original private ZIP.

A single archived supplement could look complete if a caller supplied a
total of one. Both report scopes now reject that change when the dated
register and earlier review leave the total unknown.

## R06 · Source decisions

Changing a held record with zero selected files to pending and omitting a
supporting review both passed the first implementation. The corrected
cross-check requires agreement on the inventory state and all five supporting
records. The reviewer tested every subset of the five releases in both
scopes. Omitting the latest release left eight verified originals and 23
unverified selections. The independent checks rejected 154 contradictory cases.

The [publisher evidence](publisher-components-2026-12-27.json) identifies
two additional declarations for PXD021561. The provider reports 1,424,704
bytes in total. File identity, overlap with the project and disclosure
remain unresolved. These declarations change neither the dated article
census nor the reviewed transfer.

## R06 · Handoff and evidence

The first handoff omitted the receiving result for PR 503. The reviewer
checked the 28 changed blobs and the matching trees and Strict receipts.
The failed manual qualification remains separate. The track now links to
the five-release scope and labels the earlier guide with its date.

## Integrator checks

All 64 focused tests passed. The coverage run exercised all 83 changed
executable lines. The integrator also replayed previously verified metadata
from the [registered run][registered] and [archive run][archive] locally.
For each scope, the intact case passed and each of the 31 cases omitting at
least one selected release stayed held. The rights hold and unknown totals
survived all 64 cases. These local controls confer no new transfer credit.

[registered]: https://github.com/edithatogo/rare-venomics/actions/runs/52066603905
[archive]: https://github.com/edithatogo/rare-venomics/actions/runs/51970944855
