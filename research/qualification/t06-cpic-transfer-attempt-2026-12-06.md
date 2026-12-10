# T06 CPIC release transfer attempt and native receiving continuation

6 December 2026;
[issue #117](https://github.com/edithatogo/rare-venomics/issues/117).
PR #119 and #120 have merged. The #120 receiving-main run
[47635495822](https://github.com/edithatogo/rare-venomics/actions/runs/47635495822)
at `1fa76e91ff9751f80d1b5d530b7851e2e89f9f3c` completed successfully. Downloaded
artifact 15981956214, 262119 bytes, SHA-256
`c314b4e4c299d5d1268305545702951c4362702413f1519384e1126904aaddfd`; 50 unique
ZIP members, CRC clean, full 34/34 strict checks passed, zero dirty paths, zero
exclusions, elapsed 207.551 seconds. Actual source artifact 15981386524
independently inspected; SHA-256
`41796361611ce7d524f549d1dded35aa0b5bfba13cb18b3d94057f88dc25ea2e`,
source_bytes_verified, manifest SHA-256
`f95b6ae4f1cec4b5e3fc4dbaee6e82bbd30f7e0c220607154589be8ec7a6538a`. Exact
selected source release is [the merged source
manifest](../releases/2026-12-06-cpic-change-history/source-manifest.json).

Rechecked canonical public Hub parent `3f1cb8e64d8e31e7e40773441ba6266714569d05`
and all four destination paths absent. Re-read exact provider GitHub blobs and
sizes. Attempted one parent-guarded official Hub connector commit, comprising
only the two verified original CC0 CPIC reference-history files and exact
reviewed manifest/provenance. Connector rejected the mutation: **commit: access
denied for this token.** After rejection, both the atlas parent and estate
registry revision `bc551011281caabca9cc2d6e37a72459d8367242` remained unchanged.
No upload or registry mutation observed. Do not retry with a different identity,
relax visibility/permissions, expose credentials or bypass the release gate. The
next transfer requires an authorised write-capable credential for the canonical
dataset; recheck parent, exact source bytes and destination collisions, perform
immutable read-back, and then reconcile the existing registry row. No full CPIC
database or clinical evidence publication.

## Next bounded implementation

Reuse the existing T06 CPIC source workflow, not another workflow or production
dependency. Add a read-only standard hosted job to replay all 21 rows of the
pinned CYP3A5 bundled reference from PharmCAT v3.4.0 through the merged Rust
binary, in original and reversed order (42 invocations), plus invented
unknown/unsupported input checks. Compare exact source labels and source
identity. Record aggregate counts and source/binary hashes, not individual call
outputs. Source file stays ephemeral and source-linked; bundled data
redistribution has not been cleared. This verifies table fidelity, not
independence from the table or scientific validity. No Java runtime. A separate
bounded public CPIC API probe uses the provider's [pinned API
client](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/node/cpicapi.js)
and [pinned diplotype view
schema](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/resources/db/migration/V3__views.sql)
to test the exact CYP3A5 lookup-view projection. Only observed response
identity, size, counts and disposition are retained. A failed probe remains a
recorded hold, not an apparent source acceptance. A live response does not
establish release identity or completeness; no projection published until
source/version/rights qualification. Local CPIC API HEAD attempt returned DNS
failure (curl exit 6); local Cargo absent. Hosted jobs and exact candidate
validation remain pending, not passed. No data download of other resources,
scientific analysis, deployment, toxin-related data or molecular modelling. All
milestone statuses and prerequisite edges unchanged.
