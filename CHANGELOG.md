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
