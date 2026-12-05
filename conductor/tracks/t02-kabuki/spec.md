# T02 — specification

## Objective

Test whether KMT2D-associated methylation effects and biological interpretation replicate across independent source studies.

## Scientific / governance boundary

This scientific experiment has not started. Initial public-source intake elsewhere is authorised and separately recorded; this track does not authorise disease inference or a new scientific implementation. Any source-dependent assertion requires independently verifiable evidence. Follow `conductor/workflow.md` and Ponytail decisions.

## Inputs and dependencies

See [candidate dataset register](../../../research/datasets.md), [analysis matrix](../../../research/analyses.md), and [journal routing](../../../research/journals.md). This track's relevant studies and exact eligibility must be qualified before use.

## Publication target

This track supplies **E2/E3 to the single default P1 clinical study**, together with T01/E0 source qualification and platform robustness. Follow the [experiment/publication plan](../../../research/experiment-publication-plan.md). Optional E1 technical comparisons and backend qualification are supporting material, not automatic extra papers. E1 is not a routine prerequisite; require it only if an unresolved measurement question makes it necessary for the chosen claim.

Primary Molecular Syndromology (article type checked at N3); backup European Journal of Medical Genetics. A focused T03/E4 comparison may extend the same manuscript. Use the [journal strategy](../../../research/journals.md) if the actual clinical contribution supports a different route; the track does not promise a publication.

## Exit criteria

- No overlapping participant across discovery and replication cohorts.
- Discovery features, regions/pathways and evaluation metrics frozen before test effects are inspected; replication uses the held-out cohort's own controls.
- Effect sizes, multiple-testing rules and caveats preserved; nonsignificance not misreported as absence.
- A distinct clinically interpretable result, useful failure boundary or independently valuable replication beyond merely repeating known lists; otherwise retain the benchmark without a manuscript.
- Technical platform agreement distinguished from biological transfer across different participants, recruitment settings and laboratories.

## Stop conditions

Reassess overlapping publications through N0/N2; continue only with a documented distinct contribution or justified replication. Stop if no worthwhile contribution remains, source rights are unclear, validation samples are not independent, the proposed inference is not identifiable, or simpler methods make the extra complexity unnecessary. Record an honest hold rather than invent evidence.


## Execution prerequisites

Use the task-level [dependency registry](../../dependencies.json) and [tracks order](../../tracks.md). Admit this experiment's specific datasets and selected method before execution, with actual workload-specific execution qualification on the eligible free hosted or required approved fallback route, and a current N1 freeze. Optional ports do not block a qualified reference route. The molecular, pairing and identifiability requirements in this specification remain independent gates.

**Selected-consumer rule (5 December):** prefer an eligible independent same-platform replication when feasible, without excluding an otherwise appropriate cross-platform study. Do not require optional EPIC/reference, transcript, foundation-model or paired technical work to finish before an admitted HM450-only contrast. If no distinct-participant native-control cohort is supported, retain a bounded reproducibility benchmark, not a claim of independent replication. See [dated route decision](../../../research/qualification/t02-replication-route-2026-12-05.md).
