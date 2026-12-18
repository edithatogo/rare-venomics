# Current Conductor milestones

Generated from [dependencies.json](dependencies.json). That file remains the sole
mutable readiness record. Package delivery does not change scientific acceptance.
Regenerate with:

```sh
python scripts/repo_context.py render-tracks > conductor/tracks.md
```

Read [the active work packages](work-packages.json), [delivery rules](workflow.md)
and [the context index](index.md) for ownership and relevant source evidence.
Earlier narrative and dated receipts remain in the
[historical track snapshot](policy/history/tracks-before-work-packages-20261210.txt).

## `A01.registry_policy`

Recorded status: in_progress.

Prerequisites: `T00.context`, `T00.hosted_ci`.

## `A02.security_supply_chain`

Recorded status: in_progress.

Prerequisites: `A01.registry_policy`.

## `A03.universal_health`

Recorded status: in_progress.

Prerequisites: `A01.registry_policy`.

## `A04.fair_research_software`

Recorded status: in_progress.

Prerequisites: `A01.registry_policy`.

## `A05.advanced_verification`

Recorded status: in_progress.

Prerequisites: `A03.universal_health`, `T00.strict_code`.

## `A06.release_assurance`

Recorded status: in_progress.

Prerequisites: `A02.security_supply_chain`.

## `A07.operational_maturity`

Recorded status: in_progress.

Prerequisites: `A01.registry_policy`.

## `A08.hub_assurance`

Recorded status: in_progress.

Prerequisites: `A01.registry_policy`, `T00.strict_code`.

## `T00.context`

Recorded status: complete.

Prerequisites: none.

## `T00.host_integration`

Recorded status: not_observed.

Prerequisites: `T00.context`.

## `T00.hosted_ci`

Recorded status: complete.

Prerequisites: `T00.strict_code`.

## `T00.local_runner`

Recorded status: blocked_external.

Prerequisites: `T00.context`.

## `T00.modular_workflows`

Recorded status: planned.

Prerequisites: `T00.hosted_ci`, `T08.layered_hybrid_graphrag`.

## `T00.native_hooks`

Recorded status: complete.

Prerequisites: `T00.strict_code`.

## `T00.strict_code`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T01.analysis_admission`

Recorded status: complete.

Prerequisites: `T01.initial_intake`, `T01.institutional_classification`,
`T01.reference_assets`, `T07.technical_preprocessing`.

## `T01.initial_intake`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T01.institutional_classification`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T01.ontology_context`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T08.api_catalogue`.

## `T01.reference_assets`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T01.sample_contract`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T01.initial_intake`.

## `T01.source_curation`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T01.sample_contract`.

## `T02.ready`

Recorded status: complete.

Prerequisites: `T01.analysis_admission`, `T07.selected_backend`.

## `T02.results`

Recorded status: in_progress.

Prerequisites: `T02.ready`.

## `T03.results`

Recorded status: planned.

Prerequisites: `T02.results`, `T07.selected_backend`.

## `T04.results`

Recorded status: conditional.

Prerequisites: `T03.results`.

## `T05.regulatory_model_eval`

Recorded status: conditional.

Prerequisites: `T00.hosted_ci`, `T00.strict_code`, `T01.analysis_admission`.

## `T05.results`

Recorded status: conditional.

Prerequisites: `T01.analysis_admission`, `T07.selected_backend`.

## `T05.structure_context`

Recorded status: conditional.

Prerequisites: `T00.context`, `T00.strict_code`.

## `T06.allergy_response_admission`

Recorded status: complete.

Prerequisites: `T00.context`, `T00.hosted_ci`.

## `T06.allergy_response_results`

Recorded status: complete.

Prerequisites: `T06.allergy_response_admission`.

## `T06.clinical_susceptibility_feasibility`

Recorded status: conditional.

Prerequisites: `T06.pgx_benchmark`.

## `T06.host_response_admission`

Recorded status: complete.

Prerequisites: `T00.context`, `T00.hosted_ci`.

## `T06.host_response_results`

Recorded status: complete.

Prerequisites: `T06.host_response_admission`.

## `T06.pgx_benchmark`

Recorded status: conditional.

Prerequisites: `T06.pgx_reference`, `T06.toxicology_sources`.

## `T06.pgx_reference`

Recorded status: in_progress.

Prerequisites: `T00.context`, `T00.strict_code`.

## `T06.results`

Recorded status: conditional.

Prerequisites: `T00.context`.

## `T06.toxicology_sources`

Recorded status: in_progress.

Prerequisites: `T00.context`, `T08.api_catalogue`.

## `T07.consumer_contract`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T07.selected_contract`.

## `T07.fork_baseline`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T07.fresh_reference`

Recorded status: complete.

Prerequisites: `T07.fork_baseline`.

## `T07.hm450_qc_receiver`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T07.hm450_raw_q`.

## `T07.hm450_raw_q`

Recorded status: complete.

Prerequisites: `T00.context`, `T00.strict_code`.

## `T07.protocol_freeze`

Recorded status: complete.

Prerequisites: `T01.analysis_admission`, `T07.selected_contract`.

## `T07.selected_backend`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `T07.consumer_contract`, `T07.protocol_freeze`.

## `T07.selected_contract`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T07.synthetic_consumer`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `T07.fresh_reference`.

## `T07.technical_preprocessing`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `T01.reference_assets`, `T07.selected_contract`.

## `T08.api_catalogue`

Recorded status: complete.

Prerequisites: `T00.context`.

## `T08.factorial_analysis_pipeline`

Recorded status: planned.

Prerequisites: `T00.modular_workflows`, `T08.layered_hybrid_graphrag`.

## `T08.layered_hybrid_graphrag`

Recorded status: planned.

Prerequisites: `T01.ontology_context`, `T08.silver_feature_lake`.

## `T08.silver_feature_lake`

Recorded status: planned.

Prerequisites: `T09.complete_dataset_backup`.

## `T09.complete_dataset_backup`

Recorded status: planned.

Prerequisites: `T08.api_catalogue`, `T09.hf_publication`.

## `T09.hf_publication`

Recorded status: complete.

Prerequisites: `T09.metadata_publication`, `T09.raw_mirror`.

## `T09.metadata_publication`

Recorded status: complete.

Prerequisites: `T08.api_catalogue`.

## `T09.raw_mirror`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `T01.initial_intake`,
`T09.metadata_publication`.

## `V01.aggregate_admission`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `V01.institutional`.

## `V01.aggregate_results`

Recorded status: complete.

Prerequisites: `V01.aggregate_admission`.

## `V01.clinical_source_qc`

Recorded status: complete.

Prerequisites: `V01.public_subset_bytes`.

## `V01.event_source_bytes`

Recorded status: blocked_external.

Prerequisites: `V01.source_metadata`.

## `V01.extraction_method`

Recorded status: conditional.

Prerequisites: `T00.strict_code`, `V01.clinical_source_qc`.

## `V01.hf_metadata`

Recorded status: complete.

Prerequisites: `T00.strict_code`, `V01.source_metadata`.

## `V01.institutional`

Recorded status: complete.

Prerequisites: `T00.context`.

## `V01.model_reference`

Recorded status: conditional.

Prerequisites: `T00.hosted_ci`, `T00.strict_code`, `V01.clinical_source_qc`,
`V01.institutional`.

## `V01.model_successor`

Recorded status: conditional.

Prerequisites: `V01.model_reference`.

## `V01.model_synthesis`

Recorded status: conditional.

Prerequisites: `V01.model_successor`.

## `V01.n1_admission`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `V01.clinical_source_qc`, `V01.institutional`.

## `V01.public_subset_bytes`

Recorded status: complete.

Prerequisites: `T00.context`.

## `V01.results`

Recorded status: complete.

Prerequisites: `V01.n1_admission`.

## `V01.source_metadata`

Recorded status: in_progress.

Prerequisites: `T00.context`.

## `V01.therapeutic_evidence_model`

Recorded status: conditional.

Prerequisites: `T00.hosted_ci`, `V01.institutional`, `V01.model_successor`.

## `V02.animal_evidence`

Recorded status: complete.

Prerequisites: `V02.source_feasibility`.

## `V02.animal_n1_admission`

Recorded status: complete.

Prerequisites: `T00.hosted_ci`, `V02.animal_evidence`.

## `V02.animal_results`

Recorded status: complete.

Prerequisites: `V02.animal_n1_admission`.

## `V02.results`

Recorded status: complete.

Prerequisites: `V01.results`, `V02.animal_evidence`.

## `V02.source_feasibility`

Recorded status: complete.

Prerequisites: `T00.context`.
