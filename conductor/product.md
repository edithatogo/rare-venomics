# Product / research definition

**Project name:** Rare-Venomics (`edithatogo/rare-venomics`, unchanged repository ID 1467227964). Existing Hub identifier `edithatogo/rare-omics-atlas` and scientific identifiers are retained.

**Overarching aim:** learn from public and appropriately governed molecular, experimental and clinical data about the causes and heterogeneity of human disease, including envenomation. One repository with separate scientific protocols, common source/rights/ontology/qualification tooling, and a single Conductor. Preserve existing history, dataset IDs, publication bundles and acceptance receipts.

## Stream A — Rare Disease (Rare Omics Atlas)

**Objective:** establish whether publicly accessible rare-disease methylation arrays support reproducible biology, and whether a mechanism-informed hierarchical model provides incremental, externally validated benefit over conventional per-disease analysis.

**Primary users:** clinical geneticists, translational researchers, computational biologists and clinicians working with rare developmental disorders. Later target-based toxinology studies are separate applications.

**Scientific outputs (conditional):** (1) independent Kabuki cohort reproducibility; (2) curated ontology-linked dataset catalogue; (3) cross-disease methylation/pathway comparisons; (4) disease-conditioned hierarchical model; (5) selected regulatory and genotype–toxin perturbation hypotheses.

These are capabilities and findings, not five manuscripts. Default to the [bundled clinical experiment plan](../research/experiment-publication-plan.md); metadata, backend parity and platform checks support the main clinical claim unless independently substantial evidence justifies another paper.

**Out of scope until evidence:** new methylation normalisation algorithm, bespoke R-to-Rust or Julia-to-Rust ports, universal biomedical knowledge graph, patient-specific digital twin, distributed cloud lakehouse, clinical diagnostic deployment.

**Not yet demonstrated:** literature priority, publication acceptance, cohort independence, real-world prediction, numerical equivalence of any cross-language replacement.


## Stream B: Clinical Toxinology

Study human envenomation through clinical epidemiology, exposure evidence,
treatment and host responses. [V01](tracks/v01-toxinology/index.md) owns clinical
source reconciliation, events and outcomes. Its first application is Irukandji
syndrome. Broader questions depend on useful data and a distinct scientific
contribution. Animal evidence from Stream C can inform a comparison only at the
linkage level its provenance supports.

## Stream C: Comparative Venomics

Study how variation among venomous animals relates to measured venom composition,
biological activity and human envenomation. [V02](tracks/v02-comparative-venomics/index.md)
owns animal identity, phenotype, genotype and venom evidence. Its first task is
a bounded source and linkage assessment for Irukandji, with the published paired
*Bothrops* study retained as a possible method benchmark. The plan is recorded;
source feasibility is in progress and scientific admission remains pending.

Keep the animal, specimen, venom collection, exposure and person distinct.
Record linkage level separately from measurement type: a species reference
genome, a population proteome and a patient's clinical observation do not become
an individual genomic association by sharing a taxon name. Measured venom is an
intermediate phenotype, and exposure, human biology and treatment remain part
of the research question. Scope remains clinically motivated comparative
biology; unrelated animal genomics, toxin engineering/optimisation and clinical
deployment are excluded.

## Shared and cross-stream

The existing conditional T06 owns human host molecular susceptibility and can use separately admitted exposure evidence from V02 and clinical observations from V01. Share catalogue, manifests, ontology references, rights, evidence extraction, method contracts, reproducible files, N0–N3 and CI. Maintain independent scientific admission and ownership. The broader Cairns envenomation research programme can reuse code and approved aggregate outputs; prospective registry, biobank, clinical linkage, wet lab and institutional data stay separately governed. No new data service, graph database, or duplicate statistical engine unless an actual consumer justifies it.
