# V02 next source route — 15 December 2026

MuseumVenomics now has a traceable publication-to-archive route. The final
[article][paper] identifies a versioned Zenodo record, whose metadata points to
an exact author-repository release. This is a useful lead for a future
reproducibility benchmark. The archive payload and biological observations
have not been received or qualified in this increment.

The [assessment](assessment.json) records the source observations, response
hashes, documentation findings and bounded N0 decision. The existing
[source catalogue](../v02-data-inclusion-2026-12-14/README.md) still distinguishes
received originals from references and unavailable inputs.

## MuseumVenomics provenance

| Link | Verified identity |
| --- | --- |
| Final publication | DOI `10.1111/2041-210x.70457`, published 7 December 2026 |
| Versioned archive | DOI `10.5281/zenodo.24184640`, release `v1.0.0` |
| Archive concept | DOI `10.5281/zenodo.24184639` (all versions) |
| Author release | `v1.0.0`: `44f7965fc77f019da1f3cba59ebb2effec3739c9` |
| Git tree | `14f0f80fcf197daeefd0b44aaf047deb7e0b095b` |
| Documentation | [README][author-readme] and [CC0 licence][author-licence] |

[Zenodo metadata][zenodo] advertises one ZIP, 556,010 bytes, with provider
checksum `md5:58a6689ac0e94f601fb0e406173e2452`.
[DataCite][datacite] independently records the DOI as findable, the same
version and tag relationship, and CC0. The ZIP was not downloaded, so its
checksum, contents and equality with the Git tree remain unverified.
The article has its own recorded licence; archive terms are not applied to it.

The README still uses an archive DOI placeholder. The publisher and archive
metadata supply the actual link above. Its raw-data accession remains
`PXDXXXXXX`; no concrete accession was found in the inspected documentation.
That unresolved raw-data route need not block a future question restricted to
qualified processed outputs.

## What the documentation establishes

The author README distinguishes 61 preserved snakes, 92 analysed sample rows,
and 413 published profiles. Those are different units, not a combined
independent-animal count. It also describes paired preparations from the same
individual in five species. This review did not inspect specimen rows or
verify the pairing.

The README supplies a processed-summary denominator and distinguishes its
zeros from unreported literature entries. It describes a further
renormalisation for the published comparisons. A future benchmark must name
the representation it uses and retain its missingness rules.

Some source statements still need reconciliation. The paper gives conflicting
family-level species counts and exclusion accounts. Its literature-table
description also allows a broader meaning for blanks than the README.
Findings MV02–MV05 in the assessment preserve those statements.
Different processing denominators may represent different stages; their
presence alone does not demonstrate a numerical error.

## N0 decision: benchmark-only

**Question:** Can the released processed representation support a
reproducibility benchmark with its biological units, exclusions and
measurement denominator preserved?

The source paper already addresses preservation age and gland–venom
comparisons. Reproducing those results would be a reproducibility contribution.
No new biological effect, analysis admission, N1 freeze or standalone manuscript
is claimed here. This pass completes the documentation review and identifies
the remaining evidence needed for that later decision.

For the previously received sources, the decision is **combine / benchmark-only**.
The [received Bothrops Table 2 reconstruction][scientific-use] and
[V02 curation][curation] already establish the available unit and denominator
findings. No further independent animal comparison was evidenced within the
inspected sources and this pass's scope. Missing clinical linkage does not
block the independent animal route.

Reuse the existing source, novelty and qualification tools if a later question
is admitted. No additional catalogue, analysis engine or workflow is needed
for this documentation result. No journal target is selected for it.

## Existing source gaps

The live [Morbakka Crossmark record][crossmark] reports “Document is current”
and lists no update. This closes only the earlier unverified publication-status
check. It supplies no reconciliation of the exact chromosome-8 reference,
voucher aliases or collection date. The earlier
[source-definition assessment](../v02-source-semantics-2026-12-15/assessment.json)
remains a dated historical observation.

The additional Crotalus code/documentation search found no source-specific
export dictionary. Its software/export identity, row key, aggregation,
coverage mapping and missingness definitions remain unresolved. Search
failures and coverage limits are retained in the assessment; they do not
establish that no further documentation exists.

## Delivery and scope

`WP-V02-SOURCE-ROUTE-01` owns this documentation increment. The
[prior receiving record](prior-semantics-receiving.json) reconciles PR275 and
releases the completed `WP-V02-SOURCE-SEMANTICS-01` reservations in the same
substantive package, following [workflow §5][workflow].

Current-use rights remain owner-confirmed. Existing scientific milestones
retain their finite accepted scopes. This increment acquires no specimen
payload, executes no biological analysis, extends no clinical linkage and
changes no source release or access. Prose was edited directly; Authentext
was unavailable and was not run. Candidate review and hosted verification
evidence belong in the package's PR; they are not scientific admission.

[paper]: https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210x.70457
[zenodo]: https://zenodo.org/api/records/24184640
[datacite]: https://api.datacite.org/dois/10.5281/zenodo.24184640
[author-readme]: https://github.com/DEsquerre/MuseumVenomics/blob/44f7965fc77f019da1f3cba59ebb2effec3739c9/README.md
[author-licence]: https://github.com/DEsquerre/MuseumVenomics/blob/44f7965fc77f019da1f3cba59ebb2effec3739c9/LICENSE
[crossmark]: https://crossmark.crossref.org/dialog-content?doi=10.1080%2F23802359.2026.2657115&domain=pdf&date_stamp=2026-04-24
[scientific-use]: ../scientific-use-2026-12-12/README.md
[curation]: ../venomics-curation-2026-12-11/v02/README.md
[workflow]: ../../../conductor/workflow.md#5-receive-archive-and-measure
