# Bounded DataCite relationship receiving — 20 December 2026

## Existing acceptance and current increment

This is a substantive continuation of WP-T08-SEARCHRIGHT-CATALOGUE-01, bound to
T08.api_catalogue and T09.metadata_publication. The earlier implementation and
its exact-source receipts remain unchanged historical evidence.

The observed receiving-main baseline is
`d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a`.
[Strict CI 50522831169](https://github.com/edithatogo/rare-venomics/actions/runs/50522831169)
passed the existing native and privacy jobs. The native verifier retains all 44
checks and the actual installed-hook commit replay.

The existing scheduled catalogue publisher
[run 50541566904](https://github.com/edithatogo/rare-venomics/actions/runs/50541566904)
succeeded at the historical producer pin
`9869bb68fd37c573727ab80e8790bd5556e41f37`.
Its publication receipt reported `published_verified`, nine verified objects,
Hub commit `f939bfc7e865b58faacd405f26c4bfcac0c0a048` and snapshot
`4e5a6e6ff20147e114ed8ecc28e64f2626c1f44a1cde5eea82409172d9d8fff7`.
That observation contained ten complete and eight failed source queries,
676 observations and 674 source-qualified accessions. It does not qualify
the new producer or receiver source.

## Bounded change and proposed falsification

Searchright PR #868 restores the documented OmicsDI offset contract and repairs
DataCite's valid arrays longer than 128 relationships without changing any
request, byte, page, retry, record or time budget. It validates every returned
relationship and retains the first 128 in source order, recording the original
total and whether entries were omitted.

The receiver permits the paired markers only on DataCite records. A truncated
projection is explicitly `source_reported_incomplete_unverified`.
A complete dataset query and a truncated relationship projection are separate
facts; matching metadata may remain a discovery candidate. None of these
records supplies biological linkage, independence, rights clearance or
scientific admission.

New receiver controls cover reported totals 0/1/128/129, exact retained order,
invalid types and incomplete/contradictory marker pairs, missing relationship
arrays, and markers on unrelated providers. A marker-free legacy observation
has an exact canonical-byte assertion. Related GEO-shaped identifiers remain
relationships and cannot enter primary accession lists.

The publication control retains the real deterministic receiving and existing
publisher validation while replacing only transport with the established
MemoryHub fixture. It checks byte preservation through publication and rejects
a newly rehashed projection whose marker contradicts the immutable source
export. It is a software test, not evidence of a live Hub transfer.

## Execution and receiving status

The candidate was prepared in memory for the authorized API-staging route.
No local repository or dataset retention or local native execution occurred.
Hosted focused tests, all 44 native checks, installed-hook replay, current-base
tree identity, privacy/provider/coverage gates and independent receiver review
are pending for this candidate.

Searchright PR #868 is a separate producer prerequisite. Its candidate head is
`a23f03b7164dedee191cef63ee20d32c0c8845d7`; CI and the unchanged eight-query
diagnostic replay are pending. The reviewed Rare Venomics profile remains on
the historical accepted pin until producer acceptance is observed.

OmicsDI's earlier count/pagination inconsistency remains an explicit source
hold. The strict live canary stays strict; successful DataCite evidence must
not be described as a pass of the complete dataset qualification workflow.
The downstream pin, current-main receiving and new immutable Hub readback
must be observed before this increment is described as delivered.

## Ownership

The existing Searchright package owns its receiver and publication adapter
tests. The sole root integrator receives these contributions. Eight observed
open Rare Venomics PRs #439 and #443–449 did not change the candidate's four source,
test and documentation paths or this package record. The medallion package's
existing root reservation for this package record remains intact; no overlapping
reservation or publisher workflow is added. Recheck ownership and current main
before integration and protected merge.

## Independent review and repair

An independently scoped agent, datacite_contract_review, inspected PR450 source
at `1ba6e5aae02b90f9ce2f63a132ed5fffa1d27d82` (unchanged source blobs at
`f3b11825a160aee4f0815eed37394a80133cbfa4`) against Searchright's exact
`a23f03b7164dedee191cef63ee20d32c0c8845d7` contract.
This was an actual separate-agent static review, not external scientific review
or native execution.

The reviewer found that the new publication test assumed `Payload.content`
was bytes, while the existing publisher returns a `Path` for bundle files.
The candidate now reads a Path before splitting or comparing the exact bytes,
retaining the established bytes alternative. The finding and original candidate
remain in Git history. No production publisher or transport change was needed.

The same review checked the DataCite-only paired markers, explicit array,
unsigned64-bit integer total excluding Boolean values, strict Boolean flag,
retained-count agreement, exact legacy observation, malformed and boundary
cases, lack of accession promotion, and deterministic regeneration after a
rehashed marker mutation. It found no additional source-level blocker.
Hosted native execution and current-source acceptance remain pending.
