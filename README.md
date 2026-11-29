# Rare-Venomics

Rare-Venomics brings together research on rare disease, human envenomation and variation among venomous animals. Three scientific streams share one repository and common research tools.

| Stream | Research focus | Plan and status |
|---|---|---|
| Rare Disease (Rare Omics Atlas) | Rare-disease omics and clinical interpretation, starting with independent replication of a prespecified Kabuki methylation result across cohorts and platforms. | [Existing scientific tracks](conductor/tracks.md) |
| Clinical Toxinology | Clinical features, exposure, treatment and human responses to envenomation, including venomics and toxicogenomics where they address a clinical question. | [V01 Toxinology](conductor/tracks/v01-toxinology/index.md) |
| Comparative Venomics | Animal phenotype and genotype, venom composition and biological activity, and their relationship to effects in people. | [V02 plan and source assessment](conductor/tracks/v02-comparative-venomics/index.md) |

Each stream has its own requirements for data, methods and scientific admission. T00 governance, T08 catalogue and T09 releases remain shared. T06 is a conditional cross-stream study, dependent on separately admissible data and a defensible question about host variation and exposure. See [stream ownership and scope](conductor/product.md) and the [shared capability crosswalk](conductor/capability-crosswalk.md).

The repository was renamed to `edithatogo/rare-venomics` on 25 November 2026; repository ID 1467227964 is unchanged. The Hugging Face dataset identifier `edithatogo/rare-omics-atlas` is retained to preserve its published release history.

## Current work

Use the [Conductor context](conductor/index.md) and [dependency-ordered tracks](conductor/tracks.md) for current status and remaining prerequisites. The dated receipts below document earlier work; their counts and outstanding items have not been refreshed as a current completion claim.

The first proposed rare-disease paper tests whether a prespecified Kabuki methylation result transfers across independent cohorts and platforms, with explicit limits on clinical interpretation. The programme links epigenomics to ontology context. A pooled network, additional ontology or change of programming language does not by itself establish a novel clinical finding.

V02 has an [executed source-feasibility assessment](conductor/tracks/v02-comparative-venomics/feasibility.md), a nine-source availability/linkage register and an offline metadata replay. The inspected sources do not yet establish the independently identified comparator groups and compatible outcomes needed for the proposed Irukandji species/life-stage comparison. The decision is to narrow the source work and hold clinical inference. The bounded assessment and replay are [accepted and archived](conductor/archive/v02_source_feasibility_20261129/index.md). No V02 scientific dataset or analysis has been admitted.

The [29 November provenance follow-up](research/qualification/v02-provenance-reconciliation-2026-11-29.md) corrects the Alatina specimen relationships and refines two Thai clinical reports already held by V01. It preserves genus-level identification and distinguishes reported cases from repeated pain descriptions. These details determine which animal and human observations can be compared. The original metadata projection and acquisition receipts retain their recorded identities.

The [*Bothrops atrox* study of 14 matched snake-patient pairs](https://doi.org/10.1371/journal.pntd.0008299) is a possible benchmark, conditional on confirming the source records, pairing, access and scientific suitability. V02 will distinguish direct animal-patient links from population comparisons and species-level associations. Those distinctions determine what each analysis can claim.

## Start here

1. [Conductor context](conductor/index.md), [dependency-ordered tracks](conductor/tracks.md) and [initial completion receipt](research/qualification/setup-receipt.md).
2. [Dataset register](research/datasets.md), [actual initial source checks](research/qualification/initial-source-receipt.md) and [dataset-specific rights](research/dataset-rights.md).
3. [Experiments and paper bundles](research/experiment-publication-plan.md), [priorities](research/analyses.md), [platform comparison prior art](research/platform-comparison-review.md) and [clinical journals](research/journals.md).
4. [Literature map and scheduled watch](research/literature/README.md). PubMed, OpenAlex and Europe PMC receipts support the first review; pre-analysis and post-analysis novelty gates still apply.
5. [Backend contracts](research/backend-replacement-policy.md), [Rust candidates](research/rust-candidate-audit.md), [methylation backend audit](research/methylation-backend-audit.md) and [bounded Rust roadmap](research/rust-port-roadmap.md).
6. [Logical medallion storage](research/medallion-layout.md), [reference resources and hosting](research/resources-hosting-reuse.md), [official local runner policy](research/local-development.md) and [Ponytail decisions](research/ponytail-decisions.md).

## Historical receipts: 22 and 23 November 2026

The 23 November status recorded a published official API catalogue, source/sample validation and a pinned synthetic numerical exchange verified locally through native commit hooks. Three raw archives had been verified locally, with their Hub transfer pending. Scientific analyses had not started. These receipts concern the rare-disease stream and do not establish execution of a toxinology study.

- The [source and receiving increments](research/qualification/contracts-hooks-2026-11-23.md) passed 34 strict local gates. T01a reconciled 341 public assay records while holding all actual declarations. T07a received actual files from the pinned limma producer and passed 6,912 numerical comparisons. Both increments were reviewed and archived. The receipt records native hooks requiring privacy scanning of the exact staged candidate and the full verifier for publishing commits; hosted outcomes were recorded separately.
- The pinned Conductor submodule was fetched and its project context completed in a real clone. Automatic activation by a particular host application was not observed.
- The three initial public Kabuki archives were downloaded without an application or login. Their exact bytes, SHA-256 identifiers, TAR structure and IDAT headers were checked; the source receipt records counts and limitations. Raw files were kept outside Git.
- The [Rust API catalogue](tools/catalogue/README.md) resolved all 29 sources through official NCBI/GEO and PRIDE interfaces, retaining 114 source-response receipts. Its 2,532 series-assay memberships represented 2,465 unique GEO assays, not independent participants or cohorts. [T08 was reviewed and archived](conductor/archive/t08_catalogue_20261122/index.md).
- The [Hugging Face dataset](https://huggingface.co/datasets/edithatogo/rare-omics-atlas) held 14 verified metadata/notice/manifest objects, totalling 2,304,170 bytes, at revision `3f1cb8e64d8e31e7e40773441ba6266714569d05`. One canonical entry was added to the estate registry, preserving its 78 prior entries. This first metadata publication used the Hub editor and official API read-back. At the time of the [publication receipt](research/qualification/hf-metadata-publication-2026-11-22.md), the configured GitHub workflow had not run and the raw transfer remained pending.
- The owner's [limma-rust fork](https://github.com/edithatogo/limma-rust) derives from MassDynamics, a different implementation from the previously inspected sinmojito project. The historical baseline passed 104 tests. LM01a added a fresh public R reference with 30,840 comparisons and 110-test debug/release suites. Merged [LM02a](https://github.com/edithatogo/limma-rust/pull/4) added shared identifier hygiene and strict identity checks for the four fresh cases, with 113 tests passing in each suite. Both increments were reviewed and archived. Seven historical positional cases had a sample-identity limitation; production consumer, actual local-runner and methylation acceptance were still pending in these receipts.
- The [literature addendum](research/qualification/paired-literature-addendum-2026-11-22.md) reconciled 13 studies and 17 verified study-dataset edges, including GSE154566. Possible overlap between the two E-Risk paired-array reports remained unresolved. A weekly literature watch was scheduled alongside the mandatory N0 to N3 analysis gates.

T00/T01 were partly complete at this checkpoint. The Hub publication comprised the [metadata subset](research/releases/2026-11-22/hub-staging/staging-publication-manifest.json); the [full release manifest](research/releases/2026-11-22/manifest.json) described a pending three-archive mirror. Bronze linked upstream originals and local integrity receipts. No clinical association, diagnostic performance, causal mechanism or perturbation efficacy had been estimated. Current milestones and later receipts are linked from Conductor.

## Execution and governance

Use **Rust > Julia > Python > R** among scientifically suitable implementations. A qualified existing C engine can avoid a rewrite. Keep independent numerical references. [Selected-backend qualification T07](conductor/tracks/t07-backend-qualification/index.md) precedes any clinical analysis that consumes it; optional ports do not block a qualified reference route.

Central policy is maintained in [repository-standards](https://github.com/edithatogo/repository-standards). Conductor is a pinned Git submodule at `.agents/plugins/conductor`; clone with submodules or initialise them explicitly. Reuse applicable shared GitHub defaults. Templates and runtimes require a concrete use in this repository.

Local development acceptance requires an official GitHub Actions self-hosted runner. The fork has a manual trusted-revision workflow with real checks, but registration and observed runs on the owner's machines remain external prerequisites. Cloud execution does not establish acceptance on an owner's device.

## Limits

Before disease analysis, resolve participant independence, final molecular subsets and covariates, reference annotations, institutional research classification and selected-method acceptance. Source permission and an institution's ethics determination are separate decisions.

Patient files are never committed to Git. Disease-level HPO annotations are not participant observations, and two accessions do not establish independent cohorts. V01 and V02 require their own source, biological or event identity, method, rights, institutional and applicable device evidence before scientific use. Shared tools do not transfer scientific admission between streams.

## Strict development verification

[![Codecov](https://codecov.io/gh/edithatogo/rare-venomics/graph/badge.svg)](https://app.codecov.io/gh/edithatogo/rare-venomics) | [coverage dashboard](https://app.codecov.io/gh/edithatogo/rare-venomics).

The [repository integration contract](research/repository-integration.md) assigns numerical ownership to limma and source/receiving ownership to atlas. Atlas's strict command runs a synthetic file exchange against an immutable limma commit and its independent R references. It also tests the local source/sample boundary. Passing these code checks does not admit a dataset for inference.

Install and run the pinned checks from the repository root before new code changes and after each increment:

```sh
uv sync --project tools/hf-release --frozen --python 3.15.2
uv run --project tools/hf-release --frozen --python 3.15.2 python scripts/bootstrap.py
uv run --project tools/hf-release --frozen --python 3.15.2 python scripts/verify.py --deep
```

See the [CI contract](research/ci-plan.md) for prerequisites, exact scope, receipts and template alignment. Hosted CI and the trusted manual official-device workflow reuse this command. The atlas code licence is unresolved; code checks do not establish Community Standards, scientific or actual-device acceptance.

Install the [native pre-commit hook](research/ci-plan.md#install-the-native-pre-commit-hook) in each clone before committing. It runs the pinned central privacy scanner on the actual staged candidate and the same strict verifier, refusing incomplete staging, missing tools or failed checks.
