# Changelog

This file records user-facing software release changes. Source-level research
and execution receipts retain their own dates, identities and acceptance
boundaries. An entry under Unreleased does not claim a published version.

## Unreleased

### Added

- Source-linked README badges for the implemented CI, coverage, repository
  assurance, OpenSSF Scorecard and FAIR assessment routes, with their scopes
  explained in the software-assurance guide.
- Pinned ALint and RepoHealth checks in the existing repository-assurance
  workflow, retaining actual findings and operational failures.
- A complete OpenSSF Passing proposed-answer file, with individual source
  evidence, unresolved questions and actual release gaps.
- A source-bound licensing inventory and an assessment of the work needed
  before REUSE compliance or a complete source-archive deposit is claimed.
- A release procedure covering versions, source identity, licence review,
  verification, citation metadata, archival deposition and DOI read-back.

### Changed

- FAIR assessment transport handling preserves provider failures and their
  diagnostics separately from completed five-part assessments. The workflow
  retains bounded execution and source-bound evidence instead of treating an
  unavailable assessment as a successful FAIR result.

### Release boundary

No repository software release or release tag was observed on
15 December 2026. Existing component version fields and data publication
receipts do not establish a repository software release. The first
release needs a reviewed source, actual checks, a unique tag and final
human-readable notes. Dependency or scientific changes outside this
maintenance increment remain in their owning records.

## 0.1.0-alpha.1 — catalogue toolkit source preview

Published on 16 December 2026 from source
`4da47a7cdea5ff0b85e11957d8a7c367718939af` as a GitHub prerelease.
The [release notes][preview-release] and verified
[Zenodo record][preview-doi] establish publication. Subsequent citation and
badge updates leave the original tag and deposited archive unchanged.

[preview-release]: https://github.com/edithatogo/rare-venomics/releases/tag/v0.1.0-alpha.1
[preview-doi]: https://doi.org/10.5281/zenodo.25273637

### Included software

- The Rust public-metadata catalogue and the sample-contract, ontology-context
  and pharmacogenomics reference command-line tools.
- All catalogue integration tests and the two exact reference projections
  required by the ontology-context test, with source-specific rights notices.
- A bounded source archive, exhaustive member manifest and independent archive
  verification instructions. Rust 1.95.0 and locked dependencies are required.

### Assurance changes

- Restored failure propagation for the installed native pre-commit replay after
  a recent workflow regression.
- Adopted the shared conduct policy, declared actual repository ownership, and
  documented the verified private vulnerability-reporting route.
- Qualified the official howfairis OpenSSF URL fix with the existing audited
  runtime, preserving real provider-error handling and native recommendations.

### Compatibility and limits

This is an alpha source preview, with no stable command-line compatibility
promise. It contains no participant inputs, full research results, publisher
credentials, or clinical decision system. The complete development checkout
retains the broader tests and research qualifications. Dataset and reference
terms remain separate from the original software's Apache-2.0 licence.
