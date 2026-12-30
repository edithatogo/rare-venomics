# Rare Venomics

**Kabuki blood-methylation benchmark:** 267 of 280 discovery-selected DNA
methylation sites assessed in a separately recruited cohort (95.4%) had effects
in the same direction in the primary analysis. Both prespecified models that
also adjusted for technical position on the array selected no sites in
discovery at the same statistical cutoff. The initial comparison is complete;
robustness across models and clinical diagnostic performance have not been
established.
[Full result and limitations][cpg-results].

Rare Venomics asks how reproducible rare-disease molecular effects are, what
can be learned from existing envenomation records, and how measured venom
varies among animals. Three research streams share methods and source records,
with related studies of donor-derived cells and venom immunotherapy.
Each scientific comparison has its own evidence and limits.

**[See the findings](#see-the-findings)** ·
**[Explore the methods](#explore-the-methods)**

## Programme status

Verified results as of 18 December 2026. Completion refers to the stated
comparison or audit; the wider programme remains in development.

| Research area | Status | Evidence and remaining work |
| --- | --- | --- |
| Rare disease | **Initial benchmarks complete** | [Kabuki methylation effects][cpg-results] and [descriptive regional summaries][regional-results] are reported. Regional inference, pathway and cross-disease analyses remain open. |
| Clinical toxinology | **Initial results available** | An [admission-timing reanalysis][venomics-results] and [Irukandji documentation audit][irukandji-results] are complete. For Irukandji, verified patient/event linkage and clinical extraction validation remain open. |
| Comparative venomics | **Descriptive results and a clinical pilot** | [Fourteen snake venom profiles][venomics-results] support one 14-pair snake–patient pilot. No association passed correction for multiple testing in the pilot or its [endpoint extension][bothrops-extension]. Wider comparisons need qualified measurements and independent data. |
| Related host-response work | **Benchmarks complete; susceptibility conditional** | [Four donor-derived cell contexts][venomics-results] and [11 venom-immunotherapy participants][vit-results] have been analysed descriptively. Inherited susceptibility, treatment efficacy and population effects remain unestablished. |

## See the findings

- **Rare disease:** the [completed Kabuki comparison][cpg-results] reports the
  full prespecified analyses, including the null position-adjusted discovery
  selections. The [regional extension][regional-results] summarises nearby
  sites descriptively; it does not test regional significance.
- **Clinical toxinology:** the [116-patient admission-timing
  reanalysis][venomics-results] examines how observation windows change recorded
  coagulation flags. The [Irukandji documentation audit][irukandji-results]
  distinguishes source records from verified patients and clinical events.
- **Comparative venomics:** the [14-animal description and linked
  pilot][venomics-results] and [additional clinical
  endpoints][bothrops-extension] reuse the same 14 snake–patient pairs.
- **Related host-response studies:** the [four-donor cell
  benchmark][venomics-results] and [11-person immunotherapy
  benchmark][vit-results] report sensitivity to individual donors or
  participants.

## Explore the methods

- Start with the [Kabuki study protocol][kabuki-protocol] for the source
  cohorts, prespecified models, replication and sensitivity analyses.
- The [venom and host-response report][venomics-results] and
  [immunotherapy report][vit-results] explain their biological units,
  measurements, complete analysis families and sensitivity checks.
- Use the [dataset catalogue](research/datasets.md) and
  [source rights](research/dataset-rights.md) to trace the evidence and access
  conditions. The [reproducibility guide](#development-and-reproducibility)
  covers the software and verification commands.

For prospective collaborators, the [research and analysis
plan](research/experiment-publication-plan.md) sets out follow-on questions;
the [contribution guide](CONTRIBUTING.md) explains how to propose work.

## Source archive scope

GitHub **Download ZIP** and the source archives for this revision contain the
[catalogue toolkit source preview](SOFTWARE_RELEASE.md), its complete component
tests and two reviewed reference projections. The archive excludes the wider
research corpus and other components with separate rights and qualification
requirements. Use `git clone` for the complete development and research tree.
The archive guide records exact contents, source verification
and build commands.

The first published preview is [v0.1.0-alpha.1][software-preview], archived as
[10.5281/zenodo.25273637][software-doi]. Its deposited ZIP matches the reviewed
28-file GitHub release archive. The versioned archive retains its original
source; later citation and badge updates do not rewrite that release.

[software-preview]: https://github.com/edithatogo/rare-venomics/releases/tag/v0.1.0-alpha.1
[software-doi]: https://doi.org/10.5281/zenodo.25273637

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

   Research question and first priority: How do identified venomous animals
   differ in phenotype, genotype and measured venom evidence? Establish the
   biological units and measurement context for each comparison. Questions
   about human envenomation use separately qualified links to V01 clinical
   records.

   Ownership: [V02](conductor/tracks/v02-comparative-venomics/index.md)

4. Related work: **Host response and conditional genetic susceptibility**

   Research question and first priority: Describe variation in existing
   host-response and venom-immunotherapy studies. Investigate inherited
   susceptibility only when linked host, exposure and outcome evidence
   supports the question. The completed descriptive benchmarks do not establish
   genetic susceptibility or treatment efficacy.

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
   publisher](tools/hf-release/README.md). At [PR203][pr203-receiving], the
   publisher verified the 30 inputs then registered. Of the 29 core
   accessions, 25 had selected original files registered and four retained
   rights, source-link or metadata-only dispositions. The [30 December
   Bronze receipt][bronze-dec30] covers 67 registered releases across all
   three streams. Coverage applies to the exact manifest
   objects. Whole studies, private copies and scientific use have separate
   requirements. See [automatic pickup][bronze-pickup] for how to register
   the next reviewed release.

2. Capability: Molecular preprocessing and inference

   Evidence and remaining limitation: The [canonical selected40
   history][canonical-history] records actual cohort QC, scientific admission,
   the frozen first-CpG protocol and independently received primary discovery
   on the accepted source and private execution route. All 17 original assay
   screening flags remain recorded. [PR206][cpg-results] receives discovery,
   replication, transfer and N2 for the frozen CpG comparison; additional
   methods and cohorts retain their own gates.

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

   Evidence and remaining limitation: The [V02 track][v02-track]
   links the received 14-animal descriptive result, its contribution to the
   same 14-pair clinical pilot, and later bounded source and aggregate results.
   The [source catalogue][source-catalogue]
   distinguishes preserved originals, sources available by reference and
   unresolved inputs. [Current-use rights][current-use-rights]
   are owner-confirmed. Additional comparisons retain their own evidence
   requirements; these receipts do not establish extra clinical pairs or a
   general species-level effect.
   The [15 December source-definition review][source-definition-review]
   distinguishes Crotalus count and coverage terminology from the unresolved
   export mapping needed for another comparison.
   The [MuseumVenomics qualification][museumvenomics]
   verifies the exact released archive and reconciles its sample labels,
   documented exclusions and five authored pairs. Eight summary records have
   no counterpart in the archived protein-level table. Animal independence,
   parts of the measurement provenance and source count discrepancies remain
   unresolved; the N0 decision remains benchmark-only.

6. Capability: Literature and publication

   Evidence and remaining limitation: [Dated literature
   map](research/literature/README.md), evidence-linked prior use, and N0–N3
   novelty and publication gates.

**Acquisition scope, 11 December 2026:** [PR203 receiving][pr203-receiving]
records the 30-release inventory, including 14 further processed originals
totalling 3,404,959,220 bytes. The separate registered engineering pipeline
retains two passed, 164 held and zero failed cells. No registered acquisition
stage is outstanding in the received finite selection; the four explicit
core-accession dispositions and future consumer-specific acquisitions remain.
T09's bounded estate and scheduled-trigger scope is
[complete and archived][t09-receiving].

**Next scientific work:** the [frozen canonical protocol][n1-status] and
[completed CpG benchmark][cpg-results] preserve all failed attempts, primary
replay equality and all 12 actual inference cells. The primary signal
transfers, but both array-position-adjusted discovery models select no CpGs.
The wider regional/pathway analysis and conditional EPIC corroboration remain
separately governed.

**Current operating and source status:** see the
[11 December reconciliation][t00-t01-receiving] for T00 and T01 evidence,
remaining assurance controls and source-specific holds.

The owner confirmed the institutional determination for current use on
8 December 2026; see the [current-use record][current-use-record].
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
stores separately cleared releases with immutable manifests and checksum
readback. The [source dispositions](research/experiments/source-dispositions.json)
distinguish selected originals, source-linked material and holds; [publication
receiving evidence][published-inputs] records the files verified on the Hub.

[Bronze, Silver and Gold][medallion-status] have operating workflows.
Bronze records selected sources and checksums. Silver publishes reviewed
tables and metadata within each release's permissions. The Gold catalogue
records which analyses are eligible or held. A catalogue entry alone cannot
supply an effect estimate. The [expansion plan][medallion-track] tracks the
remaining backup, feature, graph and analysis work. Quantitative analyses
read immutable files directly. Native molecular matrices retain their
assay formats. The existing
[limma-rust](https://github.com/edithatogo/limma-rust) fork owns its numerical
implementation; this repository owns exact input and receiving qualification.
See the [integration contract](research/repository-integration.md) and the
[medallion layout](research/medallion-layout.md).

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

   Start here: [Evidence standard][evidence-standard]
   · [Actual example][actual-example]

6. Looking for: Historical milestones

   Start here: [Initial setup](research/qualification/setup-receipt.md) ·
   [Source and numerical
   receiving](research/qualification/contracts-hooks-2026-11-23.md) · [Initial
   Hub release
   receipt](research/qualification/hf-metadata-publication-2026-11-22.md)

## Software assurance and citation

[![Strict CI](https://github.com/edithatogo/rare-venomics/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/edithatogo/rare-venomics/actions/workflows/ci.yml)
[![Codecov](https://codecov.io/gh/edithatogo/rare-venomics/graph/badge.svg)](https://app.codecov.io/gh/edithatogo/rare-venomics)
[![Repository assurance](https://github.com/edithatogo/rare-venomics/actions/workflows/repository-assurance.yml/badge.svg?branch=main&event=push)](https://github.com/edithatogo/rare-venomics/actions/workflows/repository-assurance.yml)
[![FAIR assessment](https://github.com/edithatogo/rare-venomics/actions/workflows/fair-software.yml/badge.svg?branch=main&event=push)](https://github.com/edithatogo/rare-venomics/actions/workflows/fair-software.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/edithatogo/rare-venomics/badge)](https://scorecard.dev/viewer/?uri=github.com/edithatogo/rare-venomics)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/18196/badge)](https://www.bestpractices.dev/projects/18196)
[![Code licence: Apache-2.0](https://img.shields.io/badge/code_licence-Apache--2.0-blue)](LICENSE)
[![Cite this software](https://img.shields.io/badge/cite-CITATION.cff-blue)](CITATION.cff)
[![Source preview](https://img.shields.io/github/v/release/edithatogo/rare-venomics?include_prereleases&label=source%20preview)](https://github.com/edithatogo/rare-venomics/releases)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25273637.svg)](https://doi.org/10.5281/zenodo.25273637)

[Assurance scope and evidence](research/software-assurance.md) explains the
checks behind the badges, advisory findings and remaining external assessments.
Repository assurance includes workflow and source analysis, the shared health
suite, ALint structure checks and a dated RepoHealth report. Scores describe
their stated scope; they do not establish scientific or clinical validity.

[FAIR software assessment](https://github.com/edithatogo/rare-venomics/actions/workflows/fair-software.yml)
reports the five software recommendations separately. Missing recommendations
remain advisory findings; failed API observations invalidate the assessment.
The [OpenSSF Best Practices entry][best-practices] is registered
and in progress.
The [source-bound assessment](.bestpractices.json) records proposed answers and
evidence, with unverified criteria left explicit. Passing has not been achieved.

[best-practices]: https://www.bestpractices.dev/en/projects/18196/passing

[Reference fixture checks](https://github.com/edithatogo/rare-venomics/actions/workflows/native-reference.yml)
qualify named technical and synthetic inputs when their selected paths change.
They do not accept all cohorts or research results. Cite the exact Git revision
using [CITATION.cff](CITATION.cff); the [software release
guide](research/software-release.md) describes versioned archival and DOI steps.
Imported material and data retain their separate rights.

### How to cite

> Mordaunt, D. (2026). *Rare Venomics* (v0.1.0-alpha.1). Zenodo.
> <https://doi.org/10.5281/zenodo.25273637>

```bibtex
@software{mordaunt_2026_rare_venomics,
  author       = {Mordaunt, Dylan},
  title        = {Rare Venomics},
  version      = {0.1.0-alpha.1},
  year         = {2026},
  month        = dec,
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25273637},
  url          = {https://github.com/edithatogo/rare-venomics}
}
```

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

Original project code in this repository uses the [Apache License,
Version 2.0](LICENSE) (`Apache-2.0`), except for the isolated `meth-qc` crate,
which uses [GPL-2.0-or-later][meth-qc-license] with a dedicated
[provenance notice][meth-qc-notice]. Source data, terminology, third-party code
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
[t09-receiving]: research/qualification/t09-estate-schedule-2026-12-08.md
[medallion-status]: research/medallion-layout.md#current-scientific-and-operational-status
[medallion-track]: conductor/tracks/t08-graphrag-factorial/index.md
[bronze-pickup]: research/medallion-layout.md#automatic-bronze-pickup
[bronze-dec30]: https://github.com/edithatogo/rare-venomics/actions/runs/52655891305
[published-inputs]: research/qualification/pr200-main-publication-independent-receiving-2026-12-10.json
[cpg-results]: research/qualification/kabuki-cpg-completion-2026-12-10.md
[pr203-receiving]: <https://github.com/edithatogo/rare-venomics/pull/203>

[t00-t01-receiving]: research/qualification/t00-t01-reconciliation-2026-12-11.md
[v02-track]: conductor/tracks/v02-comparative-venomics/index.md
[source-catalogue]: research/qualification/v02-data-inclusion-2026-12-14/README.md
[source-definition-review]: research/qualification/v02-source-semantics-2026-12-15/README.md
[evidence-standard]: <https://github.com/edithatogo/repository-standards/blob/2806127b19b0f0d50a457586a553cf1b18c72351/docs/research-experiment-evidence-standard.md>
[actual-example]: research/qualification/t07-synthetic-native-receiving-2026-12-07/README.md
[current-use-rights]: research/qualification/v02-owner-rights-2026-12-14.json
[current-use-record]: research/qualification/acquisition-admission-2026-12-08/institutional-current-use.json
[museumvenomics]: research/qualification/v02-source-route-2026-12-15/README.md

[kabuki-protocol]: research/qualification/first-science-2026-12-10/protocol.md
[venomics-results]: research/releases/2026-12-11-venomics-first-results/N2.md
[irukandji-results]: research/analyses/irukandji-clinical-information-2026-12-13/README.md
[bothrops-extension]: research/analyses/venomics-clinical-completion-2026-12-13/bothrops-extension.md
[vit-results]: research/releases/2026-12-11-venomics-vit-results/N2.md
[regional-results]: research/qualification/scientific-use-2026-12-12/README.md#kabuki-all-six-descriptive-regional-panels
[meth-qc-license]: tools/sesame-rs/crates/meth-qc/LICENSE
[meth-qc-notice]: tools/sesame-rs/crates/meth-qc/NOTICE.md
