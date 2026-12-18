# Independent review and disposition

## Exact candidate and review scope

The source and delivery reviewers used separate read-only agent contexts. Their
original machine-readable role receipts are retained as `source-review.json`
and `delivery-review.json`. They reviewed the release selection with manifest
SHA-256 `f1dd58018b42655eadd090b6bcdff8b52f9db186367bc688ff771a651a4df97c`.
The publisher implementation is bound by SHA-256
`635ffe73187f8ba752f645136cf8fbef8cf5c6f441041524060007bba0212382`.
These reviews establish bounded source and engineering findings. They are not
human peer review, scientific admission or institutional approval.

The qualification README and validation receipts were subsequently expanded to
record observed local execution limits. This did not change the reviewed source
selection or publisher. Their final Git tree remains subject to hosted checks.

## Findings and repairs

- SRC-01 to SRC-04: all 18 unique source records, all 234 compact CSV fields,
  two selected original ZIPs and three prior object references reconcile.
  Published CC BY attribution and unchanged original bytes are retained.
- SRC-05: repeated assays and unmatched comparator matrices do not establish
  independent participants or comparable clinical observations. This remains a
  scientific admission hold; no analysis is enabled by this preservation release.
- SRC-06: the source population follows the deposited specimen and primary
  Methods. Mouse muscle, bumblebee venom sacs, antivenom product and nonclinical
  venom profiles retain distinct classifications from clinical host response.
- SRC-07: the reviewer found that PXD073641 lists Trimeresurus in the repository
  species field but identifies Naja venom in its title, description and paper.
  The curator added the unresolved discrepancy to that record's limitations.
  The source reviewer rechecked the final JSON and manifest hashes.
- SRC-08: source review does not establish execution or publication. The actual
  native-hook replay, hosted checks, receiving main and immutable Hub readback
  remain mandatory delivery evidence.

## Attempted falsification and alternative interpretation

Reviewers challenged duplicate counting, accession aliases, companion modalities,
run-versus-person denominators, specimen matrices, source rights, exact byte
identity, previous archive references, URL expansion and unintended consumers.
The strongest competing interpretation is that the inventory could be mistaken
for 18 independently usable clinical datasets. Its explicit record classifications,
14 metadata-only dispositions, three reused files, two selected original files,
empty consumer list and `analysis_admitted=false` fields prevent that claim.

The delivery review compared publisher syntax trees and confirmed that the only
operational source change is two exact literal PMC URLs. Independent negative
checks rejected 24 neighbouring URL mutations. It rechecked the release pins,
archive and workbook identities, CSV mapping, registrations, destination
collisions, operational companion pin and unchanged historical baseline pin.

## Decision and remaining gates

The final source review reports no source blockers and one repaired minor
metadata finding. The engineering reviewer accepts protected integration.
Root also observed all 125 publisher tests passing and a fresh network dry-run
verifying all nine release objects. The local full verifier remains unqualified:
a native compiler was killed and the incomplete run was interrupted. Those
facts are retained in `validation.json` and `local-full-verification.json`.
The authorized API-staging route requires the actual installed-hook replay on
the exact current-base tree, current protected hosted checks and receiving
verification. Review consensus cannot override any of these gates.

R01 molecular eligibility and R04 estimation, multiplicity and effect analysis
are not applicable to this source-preservation change. They are not counted as
passes. Every record remains outside scientific analysis until its own source,
linkage, design and QC requirements have been met.

## Git-normalization amendment

Final staging identified the existing LF policy normalizing the generated CSV.
The catalogue was normalized before publication and its manifest/registry pins
were regenerated. Reconstructing CRLF reproduces the original reviewed hash;
no field value, other metadata payload or source ZIP changed. The engineering
reviewer independently checked all 18 CSV records, all five payload pins, both
registry pins and eight staged/worktree blob identities. Its bounded amendment
is retained in `line-ending-review.json`; the original reviews remain unchanged.

The final selected manifest SHA-256 is
`9d9c8028cc4451a6205aba96bb78d4cd08f27fd01a733cb0ebe2667d5bebbead`.
A fresh production publisher fetch again verified all nine objects using these
final bytes, as recorded in `publisher-git-final-network-dry-run.json`.
