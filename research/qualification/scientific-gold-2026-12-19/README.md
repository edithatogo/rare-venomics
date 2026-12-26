# Closed scientific replay and typed Gold receiving

## Current Gold publication scope

The [Gold catalogue][gold] supersedes this implementation's proposed public
transfer of a full replay carrier. GitHub retains the complete scientific
export for verification within its retention period. The public Hub receives
only the reviewed metadata projection. All historical evidence below remains
scoped to the 19 December design.

[gold]: ../medallion-gold-2026-12-26/README.md

This implementation extends the received metadata scheduler with two explicit
scientific consumers: the original first-results family and the original VIT
family. It does not register a new scientific question or reopen an original
freeze. The full original inputs, protocols, native checks, output denominators
and numerical tolerances remain authoritative.

## Admission and execution

The medallion workflow defaults to held scientific execution. Only an explicit
manual `execute_frozen_replays: true` request on the trusted current main
revision can dispatch either fixed consumer. The provider workflow identifiers
are closed in code; caller-supplied workflow names and numerical overrides are
not accepted. Other factorial cells retain their missing N1, biological-linkage,
native-export or method dispositions.

The planner binds the complete source and runtime closure, exact frozen inputs,
method, parameters, tier and whole result family into the cell identity.
At most two existing consumer jobs run concurrently. Existing suitable provider
runs are reused as cached/nonfresh observations; a newly dispatched run is
distinguished explicitly. Reconciliation preserves all attempts and every
passed, cached, failed, missing or held disposition.

A successful receipt requires the actual trusted workflow, current source,
exact run attempt, Strict qualification and complete original output bytes.
Artifact ID, size, digest and creation time are checked against the selected
provider attempt. A receipt's own success flag or a metadata graph edge cannot
supply this authority.

## Typed export

The export contains `results_index.parquet`, the sealed plan, each attempt
receipt, the complete original successful families and `output-manifest.json`.
The fixed maximum is 256 index rows, 512 files and 128 MiB for the whole export,
including the manifest. Arrow 26.0.1 types, row counts, row groups and declared
uncompressed sizes are checked before Parquet materialization.

Public receiving binds every path to one immutable Hub revision. Exact path
metadata and size bounds precede SDK downloads; complete file bytes, size and
SHA-256 follow them. The index, full inventory, plan, logical rows and original
family validators must agree before reuse.

## Sole publication boundary

The manual `hosted-gold` target is added to the existing
`.github/workflows/publish-hf.yml`. Its `gold_run_id` identifies a successful
current-main medallion run and the exact attempt's retained export. The adapter
revalidates actual provider evidence before constructing the scoped writer and
again when reading back the complete immutable export.

The existing publisher retains source cleanliness, current-main Strict,
repository-scoped OIDC, observed-parent compare-and-swap and no-overwrite
semantics. A partial or different occupied destination fails. A publication
receipt retains the observed commit if subsequent immutable readback fails.
No additional uploader, credential or paid runner is introduced.

## Retention and qualification limits

Immutable retention preserves all verified result bytes. Durable storage and
indefinite provider-backed cache qualification are separate conditions.
Current cache reuse still requires authoritative GitHub run/artifact metadata.
If that evidence expires or becomes unavailable, reuse remains held; ordinary
JSON retained in the export is not an authenticated replacement and a 404 does
not silently permit reuse. A future authenticated attestation extension would
need its own reviewed trust root and receiving qualification.

The retained export is scoped to the two existing frozen families and keeps
`scientific_admission: false`. It neither grants eligibility to other cohorts
nor promotes new regional, pathway or multi-omics studies. Those studies retain
their original source, specimen, independence, design, QC and N1 gates.

## Qualification required

Independent component review precedes integrated hosted execution. The actual
current-base candidate must pass installed native hooks, Strict, provider,
privacy, source-archive and applicable workflow checks, followed by protected
integration and fresh main receiving. Real manual replay, immutable publication
and complete remote readback are separate observations. Source review and test
fixtures alone do not establish those operational outcomes.

All repository execution uses free standard public GitHub Actions runners.
Canonical milestone status remains in `conductor/dependencies.json`.
