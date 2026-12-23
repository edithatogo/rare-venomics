# Public-context Silver receiving candidate

23 December 2026. This is a disjoint source-specific candidate for the
incumbent T08 medallion owner. It does not change the canonical schema
registry, shared workflows, publisher, dependency graph or existing
AIHW Silver release. No actual new normalization or publication receipt
has been observed for this candidate.

## Received baseline

The existing [AIHW receiving evidence](../bronze-backup-reconciliation-2026-12-19/manual-publication-receiving-2026-12-20.json)
records successful hosted-silver run 50564610729, immutable Hub commit
`ad10e775599ae7c85226275ada3f26692ff28bec`, complete byte verification of
eight objects, and the bounded twelve-row remote DuckDB join. The original
1,366 source cells, 25 suppression literals and unresolved biological
mapping are retained. Do not regenerate or overwrite that release.

## Fixed next public inputs

Reuse the public [Digital Equity archive](https://huggingface.co/datasets/edithatogo/digitalequity-public-data/tree/0e3afd440712aeb7a9f2091f8e4ed07abf3caceb)
at its immutable revision. Both inputs are derived public ABS exports,
CC BY 4.0 with attribution and applicable source-specific exceptions.
The reviewed manifest records their bytes and SHA-256; the corresponding
producer receipts remain at the same revision.

| Table | Input at pinned revision | Source grain |
| --- | --- | --- |
| Population | geography/national/sa3_meshblock_population_2021.csv | ASGS2021 spatial SA3, Census 2021 mesh-block-derived persons and dwellings |
| SEIFA | seifa/national/seifa_profiles.csv | ASGS2021 SA3, included/excluded population and population-weighted area-score distribution |

The source-linked derived inputs are not current ERP, individual patient
data, observed exposure denominators, or complete original-source mirrors.
SEIFA source population and Census spatial support differ; no residual is
allocated, no automatic cross-table join is performed and no rates are
calculated. Preserve the source counts, observed zeros, undefined fraction
nulls, labels and status. No source location-risk modelling, private data,
or new clinical or biological linkage is in scope.

## Candidate and accepting owner

`qualify.py` prepares separate typed Parquet tables, preserving the
exact source revision, hashes, geography vintage, units, source support and
rights. It uses the existing anonymous official Hub downloader and the
established pinned Arrow/DuckDB runtime. The runner downloads only two
fixed small public source objects, verifies exact length and SHA-256,
checks the closed schema and source invariants, round-trips Arrow types,
checks the complete DuckDB row readback, and records output identities.
No second uploader or service is introduced.

Synthetic contract tests are in
`scripts/tests/test_public_context_silver.py`. Their actual hosted outcome
must be observed; they do not establish real source-byte acceptance.

After review, the incumbent owner of `WP-T08-MEDALLION-CONTRACTS-01`
can invoke this candidate from the existing read-only Silver workflow
with its locked environment and a fresh runner-temp output directory:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  --with pyarrow==26.0.1 --with duckdb==2.0.1 \
  python research/qualification/public-context-silver-2026-12-23/qualify.py \
  --output-dir "$RUNNER_TEMP/public-context-silver"
```

This command is a receiving contract, not a run receipt. The current
connector has no new workflow dispatch action. The recorded incumbent
branch could not be resolved through the commit endpoint; path ownership
remains reserved until the integrator reconciles it. No shared path is
taken over by this candidate.

## Acceptance and next slices

Require actual exact-revision hosted source readback and typed generation,
source/rights and method review by the applicable agent panel, existing
native-hook/Strict/provider gates, then a named consumer and incumbent
integration into the canonical Silver contract. Use the existing scoped
publisher only after review of the exact output allowlist, CAS/no-overwrite,
immutable complete-byte readback and bounded remote query. The candidate
must not be interpreted as scientific admission or publication approval.
An external reference may be retained without duplicating original bytes
already archived by the producer.

Additional census sources (QISU, AIHW, IHACPA, ABS ERP, reimbursement and
other public aggregate tables) require exact eligible source objects,
reviewed rights and table-specific grains before adding another adapter.
Retain source-linked or held dispositions and the existing 18-source
inventory; do not add a generic loader, indiscriminate molecular source
processing or speculative platform. Qualify one actual receiving consumer
at a time under the same shared T08 owner.

## Modular hosted qualification continuation

The [public context qualification workflow](../../../.github/workflows/public-context-qualification.yml)
is a reusable, read-only GitHub Actions producer/consumer qualification.
It has a path-filtered same-repository pull-request trigger so the new
source-specific contract can be exercised without changing the incumbent
orchestrator. It has no schedule, dispatch trigger, publication role or
credential-bearing job. It is not a competing production scheduler.

The first job runs the synthetic tests, reads the two fixed eligible
public inputs with the existing downloader, verifies their hashes, and
materializes the separate typed Parquet tables. Its artifact contains
only the two tables and normalization receipt. The second job receives
that same-run artifact by ID and verifies the receipt SHA-256, source
revision, adapter identity, source pins, exact inventory, file sizes,
hashes, typed schema and row counts. It emits a separately sealed
source-support summary. Both jobs use GitHub-hosted Ubuntu and the
existing pinned Python/Arrow/DuckDB versions; no local execution.

The summary reports per-table source count totals, counts of observed
zeros and null fractions. It does not join the populations, calculate
clinical incidence or infer disadvantage at the individual level.
Output is engineering qualification evidence, not Gold scientific
results. Actual successful hosted execution remains a separate
observation; failures remain visible in the corresponding Actions run.
No real publication is performed by this workflow.

For wider modular analytics, keep the current factorial metadata runner
and separately frozen scientific consumer runner. The existing graph
and full Silver prerequisites still gate scaling. New clinical,
epidemiological and economic consumers require named source-specific
grain, units, eligibility, uncertainty, frozen estimand and approved
method/receiving contracts; no new scientific consumer is automatically
registered by this qualification. Once the incumbent accepts this
slice it can call this workflow from the existing orchestrator, rather
than duplicating its implementation. The trusted publisher remains the
sole publication route.
