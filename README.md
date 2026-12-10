# Rare Venomics

[![Strict CI](https://github.com/edithatogo/rare-venomics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/edithatogo/rare-venomics/actions/workflows/ci.yml)
[![Codecov](https://codecov.io/gh/edithatogo/rare-venomics/graph/badge.svg)](https://app.codecov.io/gh/edithatogo/rare-venomics)

**A research programme connecting rare-disease molecular biology, clinical
toxinology and comparative venomics.** The project develops reproducible methods
to investigate clinically relevant variation in molecular effects and
envenomation, with explicit source provenance, uncertainty and independent
validation.

[Research plan](research/experiment-publication-plan.md) ·
[Current tracks](conductor/tracks.md) ·
[Dataset catalogue](research/datasets.md) ·
[Hugging Face
dataset](https://huggingface.co/datasets/edithatogo/rare-omics-atlas)
· [Issues](https://github.com/edithatogo/rare-venomics/issues)

> **Research in development.** Selected40 admission and the first-CpG N1
> freeze are received; canonical primary discovery was independently accepted.
> Remaining discovery cells, replication and N2 are incomplete. Technical tests
> are not clinical validation, institutional approval or evidence of diagnostic
> performance. See the [current scientific status][n1-status].

## Research streams

1. Stream: **Rare Disease (Rare Omics Atlas)**

   Clinical question and first priority: How reproducible are rare-disease
   molecular effects? Begin with molecularly appropriate Kabuki blood
   methylation discovery and independent same-platform replication; test
   cross-platform transfer only where justified.

   Ownership: [T01–T05 and T07](conductor/tracks.md) ·
   [Issue #15](https://github.com/edithatogo/rare-venomics/issues/15)

2. Stream: **Clinical Toxinology**

   Clinical question and first priority: What additional clinical information
   can be recovered from existing envenomation records and publications?
   Reconcile Irukandji exposure, clinical outcomes, care and extraction
   uncertainty.

   Ownership: [V01](conductor/tracks/v01-toxinology/index.md) ·
   [Issue #30](https://github.com/edithatogo/rare-venomics/issues/30)

3. Stream: **Comparative Venomics**

   Clinical question and first priority: When can animal identification, life
   stage, phenotype, genotype and measured venom evidence inform human
   envenomation? Establish source-supported biological units and clinical
   linkage first.

   Ownership: [V02](conductor/tracks/v02-comparative-venomics/index.md)

4. Stream: **Conditional cross-stream work**

   Clinical question and first priority: Assess human host susceptibility and
   pharmacogenomic evidence only when the inputs and estimand support the
   question.

   Ownership: [T06](conductor/tracks/t06-toxin/index.md)

The streams share tooling, not scientific admission. Species context is not
patient exposure identity, and a disease annotation is not a patient's observed
phenotype.

## Current readiness

Completed engineering, source-preservation and selected scientific milestones
have distinct scopes. For the authoritative dependencies and newest evidence,
follow [Conductor](conductor/index.md) and the
[archive](conductor/archive/README.md).

1. Capability: API catalogue and publication

   Evidence and remaining limitation: [Rust
   catalogue](tools/catalogue/README.md) and [source-bound
   publisher](tools/hf-release/README.md). The [10 December PR200
   receiving][pr200-receiving] verifies 29 registered input releases, 204
   declared objects and 232 remote-object inventory records. These release
   counts do not mean every original file from all 29 core accessions is
   acquired or scientifically admitted.

2. Capability: Molecular preprocessing and inference

   Evidence and remaining limitation: The [canonical selected40
   history][canonical-history] records actual cohort QC, scientific admission,
   the frozen first-CpG protocol and independently received primary discovery
   on the accepted source and private execution route. All 17 original assay
   screening flags remain recorded. Remaining discovery cells, replication,
   broader methods and later source qualification retain their own gates.

3. Capability: Analytical Gold receiving

   Evidence and remaining limitation: [Named-artifact verifier and complete
   regional results](scripts/named_artifact_receiving.py), including held
   regions and separate ordinary and moderated uncertainty. [Actual receiving
   evidence and
   diagrams](research/qualification/t07-synthetic-native-receiving-2026-12-07/README.md)
   document the synthetic replay.

4. Capability: Clinical normalisation

   Evidence and remaining limitation: [OMOP
   vocabulary](scripts/omop_vocabulary.py) and [numeric measurement
   projection](scripts/omop_measurement.py) on invented fixtures. Production CDM
   loading, real terminology mappings and clinical deployment qualification
   remain separate.

5. Capability: Comparative evidence

   Evidence and remaining limitation: [V02
   feasibility](conductor/tracks/v02-comparative-venomics/feasibility.md) and
   [provenance
   corrections](research/qualification/v02-provenance-reconciliation-2026-11-29.md)
   establish source context, not an eligible species comparison.

6. Capability: Literature and publication

   Evidence and remaining limitation: [Dated literature
   map](research/literature/README.md), evidence-linked prior use, and N0–N3
   novelty and publication gates.

**Acquisition scope, 10 December 2026:** [PR200 receiving][pr200-receiving]
records four new releases with 14 original files totalling 20,842,755,452 bytes,
within the 29-release inventory above. Its separate engineering output records
2 passed, 164 held and 0 failed cells; those pipeline results do not replace the
private canonical scientific receipts. Full original-file acquisition across
all registered accessions remains incomplete. See
[PR203](https://github.com/edithatogo/rare-venomics/pull/203) for the additional
acquired source batch and its separate publication receiving. T09's bounded
estate and scheduled-trigger scope is [complete and archived][t09-receiving];
subsequent acquisition and scientific work remain with their owning tracks.

**Next scientific work:** the [frozen canonical protocol][n1-status] requires
all six discovery cells and independent export receiving before replication.
Primary discovery is accepted; two array-row discovery attempts failed with
unknown partial-fit state. A separately authorised [primary technical
replay][technical-replay] also failed; it does not change the earlier accepted
primary result. Complete and receive the remaining discovery cells before
opening the reserved replication effects. Perform the applicable N2 review
after each analysis. GSE218186 remains a conditional additional platform arm.

The owner confirmed the institutional determination for current use on
8 December 2026; see the [current-use
record](research/qualification/acquisition-admission-2026-12-08/institutional-current-use.json).
No new blanket institutional or device permission is missing for that current
use. Source-specific conditions and the separate clinical/animal scientific
gates remain applicable. Later source changes require their own qualification
and execution binding; they do not rewrite the accepted frozen protocol.

## Data and analytical architecture

The [logical medallion](research/medallion-layout.md) preserves original
evidence, source-specific semantics and reproducible results. The
[interoperability contract](research/interoperability.md) defines the intended
standard boundaries, not universal production conformance.

1. Layer: **Bronze**

   Purpose: Immutable original source references, receipts, checksums and rights

   Representation: Original source formats, reviewed public metadata, ignored
   local raw cache

2. Layer: **Silver**

   Purpose: Normalised identities, ontology mappings, clinical observations,
   specimen/assay relationships, eligibility and QC

   Representation: Domain-specific contracts: OMOP CDM, GA4GH Phenopackets/VRS,
   native molecular matrices and Darwin Core as appropriate

3. Layer: **Gold**

   Purpose: Versioned analytical outputs, effect estimates and uncertainty,
   evaluation and publication evidence

   Representation: Named result families, explicit holds, manifests, figures and
   tables

GitHub contains code, reviewed metadata, contracts and reproducibility evidence;
[Hugging Face](https://huggingface.co/datasets/edithatogo/rare-omics-atlas)
stores only separately cleared data releases. Native molecular matrices stay in
suitable formats rather than being forced into a clinical CDM. The existing
[limma-rust](https://github.com/edithatogo/limma-rust) fork owns its numerical
implementation; this repository owns exact input and receiving qualification.
See the [integration contract](research/repository-integration.md).

## Explore the project

1. Looking for: Scientific questions, analyses and publication strategy

   Start here: [Experiments and paper
   bundles](research/experiment-publication-plan.md) ·
   [Analyses](research/analyses.md) · [Journal routing](research/journals.md)

2. Looking for: Source inventory, provenance and access

   Start here: [Dataset register](research/datasets.md) ·
   [Rights](research/dataset-rights.md) · [Original source
   receipt](research/qualification/initial-source-receipt.md)

3. Looking for: Engineering and governance

   Start here: [Conductor tracks](conductor/tracks.md) · [Capability
   crosswalk](conductor/capability-crosswalk.md) · [CI
   contract](research/ci-plan.md)

4. Looking for: Dataset and release tools

   Start here: [Catalogue CLI](tools/catalogue/README.md) ·
   [Publisher](tools/hf-release/README.md) · [T09 release
   status](conductor/archive/t09_hf_medallion_20261122/index.md)

5. Looking for: Reproducible research

   Start here: [Evidence
   standard](https://github.com/edithatogo/repository-standards/blob/2806127b19b0f0d50a457586a553cf1b18c72351/docs/research-experiment-evidence-standard.md)
   · [Actual
   example](research/qualification/t07-synthetic-native-receiving-2026-12-07/README.md)

6. Looking for: Historical milestones

   Start here: [Initial setup](research/qualification/setup-receipt.md) ·
   [Source and numerical
   receiving](research/qualification/contracts-hooks-2026-11-23.md) · [Initial
   Hub release
   receipt](research/qualification/hf-metadata-publication-2026-11-22.md)

## Development and reproducibility

Use **Rust > Julia > Python > R** among scientifically appropriate
implementations; retain established specialist engines and independent numerical
oracles. Development uses the pinned toolchain and [hosted-first execution
policy](research/local-development.md). Standard free GitHub-hosted runners are
the default for eligible workloads; use an approved secure or official local
fallback only where the workload genuinely requires it.

From a complete checkout:

```sh
git clone --recurse-submodules https://github.com/edithatogo/rare-venomics.git
cd rare-venomics
uv sync --project tools/hf-release --frozen --python 3.15.2
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bootstrap.py
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

Consult [exact prerequisites and native hook installation](research/ci-plan.md)
before committing. The verifier includes the history scan, native-hook/strict
checks, dependency advisories, coverage and actual pinned numerical exchange.
Protected integration requires current-base checks, review and receiving-main
verification.

For contributions, follow [AGENTS.md](AGENTS.md), the [research operating
procedure](conductor/workflow.md) and central
[repository-standards](https://github.com/edithatogo/repository-standards). Keep
related code, tests, documentation and Conductor changes together; retain
evidence of failed and superseded attempts.

## Licensing, data rights and research use

Original project code in this repository is licensed under the [Apache License,
Version 2.0](LICENSE) (`Apache-2.0`). Source data, terminology, third-party code
and imported artifacts retain their own licences, notices and restrictions; this
code licence does not relicense them. See [dataset
rights](research/dataset-rights.md) and [source access and
ethics](research/source-access-ethics.md). Public availability does not itself
establish a right to redistribute or a determination of research ethics.

Do not commit patient files, identifying clinical narratives, restricted source
payloads or credentials. The project is not a clinical decision-support system.
Scientific admission, independent validation, clinical interpretation and
institutional approval remain separate requirements.

*Repository identity:* renamed from Rare Omics Atlas to
`edithatogo/rare-venomics` on 25 November 2026 (repository ID 1467227964). The
original Hugging Face dataset identifier is retained for immutable release
continuity.

[n1-status]: conductor/tracks/t07-backend-qualification/n1.md
[canonical-history]: research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json
[pr200-receiving]: research/qualification/pr200-main-publication-independent-receiving-2026-12-10.json
[t09-receiving]: research/qualification/t09-estate-schedule-2026-12-08.md
[technical-replay]: research/qualification/canonical-primary-technical-replay-metadata-addendum-2026-12-10.json
