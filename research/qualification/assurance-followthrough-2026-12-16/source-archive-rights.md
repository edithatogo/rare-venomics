# Catalogue preview: exact source rights

Assessment: **16 December 2026, Australia/Brisbane**. Reference/source blobs
inspected at `acff81187f583a468b25f25f383148b44ec2cdd0` remain unchanged on
`9c37b75adde32431664aa82a349d778319daf04e`. This assesses the proposed
`v0.1.0-alpha.1` source preview; it is not a release/DOI receipt.

The [manifest](../../../software-release-manifest.json) selects all 14 catalogue
files, their two reference projections, release metadata/documentation and the
archive verifier/tests. No dependency source, binary, full ontology, research
payload, PGxCorpus table, Security Insights schema, EpiSignalR BED or submodule
content is included. Original software retains the existing Apache-2.0 licence.
Selected-source inspection found no retained third-party source file or upstream
copyright notice to replace. No exclusive ownership or whole-project SPDX
copyright assertion is introduced. Cargo dependencies retain their own licences
and are obtained separately.

## Five-row disease crosswalk

Path: `research/registries/initial-disease-crosswalk.tsv`.
Git blob: `59123737c5d22fdf21cf3a5a8ea9bd24f09db66d`.

Inspection of the header and five rows found MONDO labels/IDs, gene relations,
source-attributed OMIM/Orphanet cross-references, source hashes/versions, project
notes and aggregate HPOA counts. It contains no HPO term list, annotation row,
phenotype profile or OMIM prose. Original HPO files remain unchanged outside Git.

The [official MONDO page](https://mondo.monarchinitiative.org/pages/download/)
declares CC BY 4.0. The
[original source receipt](https://github.com/edithatogo/rare-venomics/blob/acff81187f583a468b25f25f383148b44ec2cdd0/research/qualification/ontology-source-receipt.md)
records actual byte checks and source terms. Retain **MONDO, Monarch Initiative,
release 2026-07-06**, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
and the transformation notice: selected source assertions were represented as
this five-row table. Apache-2.0 does not replace the terms for those fields.

The [official HPO terms](https://human-phenotype-ontology.github.io/license.html)
permit use with acknowledgement/citation, public version information and
preservation of HPO file content/logical relationships. This TSV is an original
mapping/aggregate summary, not an HPO file or altered ontology. Its HPO fields
are counts and source-version identifiers. This narrow review admits this
unchanged summary with the HPO acknowledgement, citation, dates and integrity
terms preserved in [the release guide](../../../SOFTWARE_RELEASE.md). It does
not relicense HPO as Apache-2.0, CC0 or CC BY or admit an annotation mirror.

The earlier receipt left downstream redistribution review separate; this
disposition covers this one exact projection. No broader ontology condition,
scientific admission or independent OMIM/Orphanet licence is resolved.

## Five-record HGNC projection

Path: `research/registries/hgnc-gene-references.json`.
Git blob: `7d423f190a6271113ce536e6f2c2ee0b64122014`.

The file selects five records from **6 October 2026** and retains complete and
withdrawn source generations/hashes. The
[official HGNC licence](https://www.genenames.org/about/license/) permits reuse
under CC0. The
[source qualification](https://github.com/edithatogo/rare-venomics/blob/acff81187f583a468b25f25f383148b44ec2cdd0/research/qualification/hgnc-context-2026-11-25.md)
identifies this projection. Retain its source declarations and attribution to
**HGNC, HUGO Gene Nomenclature Committee, University of Cambridge**,
[RRID:SCR_002827](https://scicrunch.org/resolver/SCR_002827). This permits the
selected projection; it does not make it a complete HGNC resolver.

## Archive mechanism and compatibility

GitHub documents that its
[source archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives)
use `git archive`. [Git's contract](https://git-scm.com/docs/git-archive) applies
`export-ignore` from the archived tree. The committed policy excludes by default
and permits only manifest paths and their parents. An actual GitHub ZIP must
still be compared with the exact reviewed manifest before publication.

These attributes affect every generated source archive of commits containing
them, including main's Download ZIP. The root README and release guide disclose
this change and direct full-project consumers to Git clones. A scoped search of
workflows, scripts, tools and development/integration docs found no consumer of
this repository's archive/zipball/tarball URLs. Existing Actions checkouts use
Git. External users are not observable in that search; the visible migration
note remains necessary. Full repository tests and scientific sources stay in Git.

The current inspected
[Zenodo source](https://github.com/zenodo/zenodo-rdm/tree/cb627ccb27f271636caeada1471e95b31f291b17)
selects `ZenodoVCSRelease` and pins `invenio-vcs 0.7.4` with
`invenio-rdm-records 38.2.0`. Its
[GitHub provider](https://github.com/inveniosoftware/invenio-vcs/blob/v0.7.4/invenio_vcs/contrib/github.py)
reads `release.zipball_url`, and the
[VCS API](https://github.com/inveniosoftware/invenio-vcs/blob/v0.7.4/invenio_vcs/api.py)
fetches that ZIP. The
[RDM release handler](https://github.com/inveniosoftware/invenio-rdm-records/blob/v38.2.0/invenio_rdm_records/services/vcs/release.py)
streams it into one deposit file. An attached GitHub asset does not replace this
source ZIP. CFF supplies metadata; `.zenodo.json` would override it, not select
archive paths.

The provider's release predicate accepts `published` or `released` events when
the release is not a draft; it does not exclude prereleases. Its documentation
explicitly includes prereleases. Keep GitHub `prerelease=true` for the alpha
preview. A successful event/deposit and its files still require actual read-back.

Protected receiving, source/tag binding, full candidate checks, archive member
verification and the extracted toolkit build/tests remain prerequisites.
No uploader, new credential, automatic publisher, whole-repository REUSE
result, SLSA level or scientific acceptance is created by this assessment.
Unselected research material retains its existing terms and unknowns.
