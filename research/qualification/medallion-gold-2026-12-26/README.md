# Gold catalogue and replay evidence

The catalogue answers three questions. Which older studies have reviewed
evidence? Which Silver tables did the graph actually receive? Which metadata
checks ran, were reused, or remain on hold?

A row in one inventory does not confer admission in another. In particular,
the 25 planning descriptors are distinct from the four received Silver
datasets. No link from a release name to a participant or biological pair is
inferred. All 450 planned cells retain their scientific hold.

## What a release contains

The public dataset is `edithatogo/rare-omics-atlas`. At a verified immutable
Hub revision, the directory is
`gold/medallion/v1/<metadata_key>/<content_id>/`. Use the revision and path
in the successful publication receipt. Each ID is a SHA-256 digest. The key
binds the complete uncached plan, inputs, methods, code and runtime. The
content ID binds the canonical manifest before its own ID is added. Nothing
writes a mutable “latest” file.

- File: `bronze_sources.parquet`
  - Grain and use: Six release manifests. Three contribute to one CPIC
    publication.

- File: `silver_tables.parquet`
  - Grain and use: Thirteen immutable addresses with hashes, sizes, counts,
    source review and mapping holds.

- File: `results_index.parquet`
  - Grain and use: One row per cell. Includes both inputs, decision, reason,
    evidence hash and scientific hold.

- File: `study_evidence.parquet`
  - Grain and use: Fifteen historical scopes. Check units, dependence and
    interpretation limits before comparison.

- File: `frozen_families.parquet`
  - Grain and use: One row per replay attempt. Counts refer to output files.

- File: `layer-3.json`
  - Grain and use: Metadata edges, receipts and the two validated historical
    families, bound to the original graph revision.

- File: `output-manifest.json`
  - Grain and use: Run, attempt, source, cache provenance, checksums, counts
    and typed table digests.

- File: `NOTICE.md`
  - Grain and use: Interpretation, attribution and source conditions.

The public index records completed metadata checks consistently across runs.
The manifest reports `metadata.counts` for this run. A cold run can complete
41 checks in eight shards. A matching warm run can reuse all 41 with zero
shards. Both indexes retain 302 holds and 107 inapplicable decisions. The
holds cover 300 pairs lacking reviewed links and two stream references without
a dataset. None of these states is a statistical result.

### Reading the evidence

Join Bronze to Silver on both `dataset_id` and `normalization_id`. Select
distinct releases before counting sources. Use each table's original unit.
The 17 methylation keys and 192 expression assays describe cell-line work.
The 32 CPIC workbooks cover two editions. All 16 unpinned gene mappings, the
missing gene–drug table, 25,035 expression mappings and the AIHW ontology link
remain held. Address probes verify four-byte ranges and row counts. Original
publication receipts supply the complete file hashes.

In [the reviewed report selection](study-reports.json), Kabuki discovery and
replication underpin six descriptive regional panels. The eAtlas reports reuse
source records. Venom distances, the clinical pilot and its extension use the
same animals. The source-adjudication subset does not extend the original PGx
benchmark. A shared `dependency_group` flags known overlap. Different groups
alone cannot establish independence. The T06 work remains related work.

The two historical families are separate from fresh replay. First-results
has five registered output files and VIT has three. Their historical manifests,
N2 decisions, protocols, executions, input identities, outputs and distinct Hub
revisions are reconstructed on the trusted route. A held replay can coexist
with a verified historical record. Only `passed` represents a newly launched
successful replay. `cached` requires actual provider evidence.

## Running and receiving

1. The [orchestrator][workflow]
   plans on the verified graph. Schedules and ordinary dispatches leave both
   numerical consumers held. Same-repository pull requests build an explicitly
   ineligible preview. The historical readback and cache are main-only.
2. For the two original frozen analyses, a trusted manual dispatch on qualified
   current main must explicitly select `execute_frozen_replays=true`. Keep the
   original protocol, QC, independent units and full output families. No
   other consumer or scientific parameters are accepted.
3. The [receiver](../../../scripts/medallion_gold.py) reconstructs all decisions
   and the Layer 3 sidecar. It verifies current-attempt evidence, including the
   full scientific hold list. Failed or missing current receipts cannot be
   replaced by earlier successes. Retry the **whole workflow** when the
   attempt changes. Earlier status-only failures remain in the audit.
4. After a successful main run and Strict qualification, the existing
   [publisher](../../../.github/workflows/publish-hf.yml) accepts
   `target=hosted-gold` and its `gold_run_id`. It verifies the graph, metadata,
   numerical and public archives. The [adapter][adapter]
   regenerates every public byte and compares the producer copy. Upload is
   bound to the dry receipt, exact source, attempt and object inventory.
   It uses the existing scoped writer and compare-and-swap guard. Partial or
   different occupied destinations fail. An identical destination is read
   back without replacement.
5. Confirm the immutable revision, eight verified files, decoded schemas and
   logical row digests. Verify a second run against the same metadata key.
   The cache pins one revision, reads all eight objects, reconstructs five
   stable metadata files and validates the notice. The variable replay table
   gives no authority to skip scientific work. A missing key schedules the
   full plan. Inconsistent evidence stops reuse.

The complete numerical carrier stays in the original GitHub workflow under
its retention policy. Its own typed index is bounded at 256 attempts and
its inventory at 512 files and 128 MiB. This release publishes no feature
vectors, individual differences, extrema, narratives or participant tables.
The historical catalogue does not extend the lifetime of a provider archive.
A verified expired provider cannot supply a cache hit. Missing or ambiguous
provider evidence blocks acceptance. An enabled replay then fails.

## Verification boundary

The [review record](review.json) distinguishes independent static checks,
offline tests and hosted evidence. The [medallion layout][layout]
and [track](../../../conductor/tracks/t08-graphrag-factorial/plan.md) describe
the parent programme. This implementation changes no N1 choice, clinical
claim, scientific admission or milestone readiness.

Three read-only reviewers examined the interpretation of the studies, the
producer and consumer code, and disclosure and reproducibility. They found
that the earlier transfer could mirror individual values. Other findings
included stale attempt identity, incomplete historical checks and ambiguous
counts on reuse. The receiver now verifies the entire family and regenerates
the public projection independently. The review keeps live operational
acceptance open until the hosted run, immutable readback and warm run pass.

[workflow]: ../../../.github/workflows/medallion-graphrag-orchestrator.yml
[adapter]: ../../../tools/hf-release/gold_release.py
[layout]: ../../medallion-layout.md
