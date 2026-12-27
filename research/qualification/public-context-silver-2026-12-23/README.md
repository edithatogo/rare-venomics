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

- **Table** Population
  - **Input at pinned revision**
    geography/national/sa3_meshblock_population_2021.csv
  - **Source grain** ASGS2021 spatial SA3, Census 2021 mesh-block-derived
    persons and dwellings
- **Table** SEIFA
  - **Input at pinned revision** seifa/national/seifa_profiles.csv
  - **Source grain** ASGS2021 SA3, included/excluded population and
    population-weighted area-score distribution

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

## Observed hosted normalization and next aggregate replay

The [23 December hosted run][context-run] at PR head
`48a8f00d62ee1e69b70052b13ecbd1a503ed1d9f` completed both jobs:
normalization (158590505754) and summarization (158590852438). The provider
reported these distinct artifact archives:

- **Artifact** public-context-silver-1
  - **ID** 17662098597
  - **Bytes** 21878
  - **Provider archive SHA-256**
    5092785b4732c13b43d4058a1c925385d9cdddb67674b5adfc08e69ce3e51a25
- **Artifact** public-context-summary-1
  - **ID** 17663620928
  - **Bytes** 865
  - **Provider archive SHA-256**
    ada9f2a61d8fe328f80c945dce70a051fbc7580d3a9e557f5ddf036ee041aac2

These are provider-reported archive identities and actual job outcomes,
not a separate full artifact download/byte verification. The independent
[Strict run][strict-run] failed its native-hook contracts step; the FAIR
advisory run 51334699725 also failed. Two Markdown prose violations in
the roadmap were corrected in the candidate without changing the
contracts or suppressing the historical failures. Fresh full checks,
review and protected receiving are still needed.

The third reusable hosted job adds a bounded analytical replay, not a
new frozen scientific consumer. It receives the same-run source-support
summary by artifact ID and verifies its exact receipt hash. It reuses
the existing qualified AIHW aggregate reader and complete 12-category
partition. It preserves the published age/remoteness and category
counts, percentages and rates as exact source literals; it does not
recompute population rates, reconstruct suppressed cells, or count
unique people. No join is performed with the 2021 population or SEIFA.

The economic module receives only the fixed public pricing constants
file from [Dapane at its immutable revision][dapane-pin]. Its expected
Git blob identity is `90172c3fe820ae86fd2a83f2e7917395d95c3cad`.
The 2025–26 and 2026–27 NEP values are corroborated by the respective
[IHACPA 2025 announcement][nep25] and [2026 announcement][nep26].
Each value is a funding benchmark in AUD per NWAU of that edition,
not an observed economic cost. The six illustrative scenarios use
only hypothetical weighted activity (0.5, 1 and 2 NWAU per edition).
They are not applied to any observed envenomation counts or people.
No actual payment, cost-of-illness, effectiveness, or inflation
comparison is inferred. Upstream code is not executed.

The added source-support and replay artifacts are separately sealed
in the same Actions run. Synthetic contract tests cover complete
category partitions, changed price editions, source identity and
arithmetic. New scientific analyses require separate V01 source and
N0/N1 admission, compatible denominators, qualified costs and resource
quantities, uncertainty, a frozen estimand and actual hosted receiving.
No new scientific acceptance, public Hub transfer or milestone promotion
follows from the replay.

[context-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51334699606
[strict-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51334699614
[dapane-pin]: https://github.com/edithatogo/dapane/blob/41a34e1be3136ad714675aee0d82bdf015ee13ab/providers/mchs/nwau_py/data/pricing_constants.json
[nep25]: https://www.ihacpa.gov.au/news/ihacpa-releases-national-efficient-price-and-national-efficient-cost-determinations-2025-26
[nep26]: https://www.ihacpa.gov.au/news/ihacpa-releases-2026-27-national-efficient-price-and-national-efficient-cost-determinations-public-hospitals

## First Platinum synthesis qualification

The [expanded hosted run][aggregate-run] at source
`6740e53d0e2f8212e906f76d3d308251efa91eb8` completed normalization,
summarization and aggregate replay successfully. Its provider-reported
archive identities were:

- **Artifact** public-context-silver-1
  - **ID** 17666967685
  - **Bytes** 21879
  - **Provider archive SHA-256**
    5e24e0349590959e049c8bbb6bbf3f3c7a452866c18f7d9434117b45f14c3e30
- **Artifact** public-context-summary-1
  - **ID** 17667395950
  - **Bytes** 866
  - **Provider archive SHA-256**
    a1ffdd969782b9c2ae00025dcb901edfb1cbf0aeaafbe9ab4929814df85dab14
- **Artifact** public-aggregate-replay-1
  - **ID** 17666637437
  - **Bytes** 3079
  - **Provider archive SHA-256**
    fe1ebaee5f86354e862c10a43d0955ab00b2ff907172413d6946e46a4d4d3126

These are job outcomes and provider archive metadata, not independently
downloaded archive-byte verification. The separate FAIR advisory failed;
full Strict receiving was still pending at inspection.

The named first Platinum consumer is V01 public aggregate hospital
service-planning research. The product is the Australian envenomation
service-planning evidence and parameter register. It integrates only
the accepted historical public Australian aggregate result scopes in
the 11 December Gold V01 release, public ABS-derived context and
separate synthetic funding scenarios. The Gold bytes, N2 record and
source notice are pinned at immutable Hub revision
`b3d44791001b18ffc4a49cf7193ef63daf1d9c86`.
The receiver validates complete selected object identities and the
bounded N2 acceptance and reconciles the selected AIHW values to the
same-run replay. No private clinical input or new individual analysis
is selected. AVIP and AIHW share NHMD provenance; their published
counts remain separate, not an independent-cohort pooled total.

The fourth read-only hosted job receives exact same-run support and
replay artifacts and produces a three-file qualification candidate:

- `evidence-register.json`: source-specific historical evidence,
  lineage, context, hypothetical funding, limitations and decision holds.
- `evidence-brief.md`: human-readable interpretation and scope.
- `manifest.json`: exact selected output bytes and SHA-256.

The consumer can use the register to identify what public evidence is
available and what inputs are still needed for service planning.
Local demand, incidence/trend, cost-of-illness and cost-effectiveness
remain explicitly held. No synthetic funding scenario is applied to
observed historical cases. No fresh scientific inference, production
Platinum acceptance, policy recommendation or publication is claimed.
This is an engineering qualification candidate for the existing
trusted publisher, not an additional release path.

Production receiving still requires the actual fourth-job artifact,
independent panel review of source, economic and overlap semantics,
full applicable native-hook/Strict/provider gates, and immutable
publication/readback via the existing incumbent publisher. The
generic Gold indexing/publication failure in the 20 December receiving
record is not cleared by this selected historical N2 scope. No new
lakehouse, storage repository or scheduler is warranted.

[aggregate-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51343106531

## Observed Platinum qualification and infrastructure decision

The [four-stage hosted run][platinum-qualification] at candidate
`a01cb255b3bb2d06dec685c8fb00fd7daf54093b` passed normalization,
summarization, aggregate replay and Platinum synthesis. The final
job 158624837229 passed the candidate generator and exact complete
family sealing. Provider-reported artifact
`public-platinum-candidate-1` (17667014623) contains 3,767 compressed
bytes, archive SHA-256
`f24185a301c3eb9ce3ad82f4990979b1a315d821d43efa7715a52a7c309788c9`.
This is observed job success and provider archive metadata, not
a separate archive-byte readback or production publication.
The prior candidate's Strict run 51343106575 was cancelled, and the
successful qualification head's Strict run 51344586344 was still
running at observation. Its separate FAIR advisory failed.

The [measured adoption gate][infrastructure-decision] retains the
current stack and the exact run's artifact sizes and observed log
spans. The result demonstrates a small successful hosted workload;
it does not qualify future large-scale resource budgets. No additional
infrastructure, migration or paid compute is justified by this evidence.
Production Platinum acceptance, actual agent-panel review, protected
receiving and existing trusted immutable Hub publication remain open.

[platinum-qualification]: https://github.com/edithatogo/rare-venomics/actions/runs/51344586462
[infrastructure-decision]: ../../../conductor/tracks/t08-graphrag-factorial/open-toxinology-roadmap.md#7-measured-infrastructure-adoption-gate
