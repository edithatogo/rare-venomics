# V02 molecular-reference independent review

## Decision

Accept the exact reviewed code, corrected source metadata and public documents
for the repository's existing receiving gates. No substantive code or metadata
finding remains open. This review does not establish a merge, final release
selection, hosted acceptance or Hugging Face delivery.

The reviewer remained read-only. One actual child agent reviewed the code and
source metadata and executed offline engineering checks. A second actual child
agent reviewed five disclosure documents. These are AI-agent reviews; they are
not human expert review or independent-model validation.

## Repaired findings

1. **Lossy input coercion:** the initial adapter converted invalid floating or
   Boolean lengths and counts into successful checks. The repair validates
   exact integer shapes and canonical count strings before reconciliation.
   Canonical search UID strings and matching summary UIDs are also required.
   All original counterexamples and eight additional UID challenges reject.
2. **Evidence binding:** the initial audit rehashed a comparison path after
   consuming it. A path mutation could therefore change the reported input
   identity. The repaired loader returns identities derived from the same
   captured bytes it validated. The changed-during-fetch counterexample now
   retains the original consumed hash, and replay binds all seven inputs.
3. **Coverage wording:** the qualification README now states explicitly that
   search-ID coverage is unverified (`null`), although saved record counts
   agree. Count equality does not recover the original search-ID body.
4. **Public metadata:** the source recovery projection replaces unnecessary
   absolute workspace locations with logical private IDs or repository-relative
   paths. It retains the original private review hash and all source facts.

The initial failed engineering review and both document findings remain
recorded. The initial run passed 11 focused tests while exposing two independent
engineering failures; those failures have not been discarded.

## Exact reviewed candidate

The existing PR235 ancestry was preserved. Review acceptance binds the file
hashes below rather than an unobserved final merge commit. Full SHA-256 values
and every inspected file identity are recorded in `independent-review.json`.

| Object | Bytes | SHA-256 prefix |
| --- | ---: | --- |
| Molecular helper | 29,370 | `903ce06b65de` |
| Focused tests | 21,590 | `1f2289457302` |
| Offline replay | 3,577 | `633943204234` |
| Public source recovery | 10,212 | `f8adb8a52dad` |
| Corrected reconciliation | 5,735 | `3cdb82747e8a` |

The three retained original query/provenance JSON files and both source
inventories are byte-identical to PR235 head
`2a9bea495a5b042b39663416052ec7fa78d9837c`. The historical README adds a
superseding interpretation; it does not silently rewrite the old outputs.

## Actual verification

Python 3.15.2 executed byte-identical reviewer copies with socket connection
APIs blocked. All 14 focused tests passed. All 15 reviewer check groups passed;
one group wraps that focused suite, so there are 14 further independent groups.
Six final metadata rechecks also passed. Exact commands, outputs, hashes and
initial failures remain retained in the review evidence.

The independently executed offline replay equals the corrected production
reconciliation in every top-level field except its execution timestamp. This
comparison includes all seven input identities and both code hashes. It makes
zero HTTP requests and does not reconstruct historical response bodies.

## Source result and limits

All 16 accession/version/length pins match the original accepted source oracle
and the saved 45-record query snapshot. Expected lengths were not taken from
that query. The accepted private comparison remains exactly 60,677 bytes with
SHA-256
`6271a6f70d45061e9e7bc53f1117297f54333a14cfe145ccc6aa53bcb5345449`.

| Reference family | Records | Total length |
| --- | ---: | ---: |
| BK source records | 8 | 27,688 bp |
| PV source records | 8 | 17,989 bp |

Without the private comparison, the helper still retains all eight BK versions
but marks their expected lengths unavailable. Such entries cannot count as
successful length matches. Duplicate records, malformed lengths, missing
expected records and incompatible source mappings have regression controls.

The retained query contains 45 unique summaries against a reported count of
45. Search-ID coverage remains unverified. No 702 bp whole-record length was
observed in those summaries; the cited paper identity, feature or subsequence
absence, and database-wide absence remain unresolved. Sixteen references do
not establish sixteen independent animals, orthology, function, clinical
linkage or an extension of the fourteen-pair study.

The Bothrops and Cubozoa references and Europe PMC first pages remain bounded
query examples. They establish no complete inventory, measured-protein
identification, validated structure or novelty finding. The source and query
limits remain explicit in both the corrected report and the release notice.

## Disclosure and remaining gates

The inspected public documents, code and tests contain no raw source sequence,
complete private comparison, source archive, clinical narrative or individual
clinical annotation. Repository code retains Apache-2.0 terms; no new licence
claim is made over underlying third-party sources. Original private material
remains outside the selected public projection.

The prepared release describes the existing trusted publisher and adds no
scientific consumer. The final manifest was not available for this review, so
exact selection acceptance is still pending. The existing installed-hook,
current-head hosted checks, receiving-main verification and immutable Hub
read-back also remain separate requirements. None is replaced by this review.
