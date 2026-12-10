# T06 — specification

## Objective

Study host response independently using existing observational or previously
generated experimental data. Keep the original genetic-susceptibility question
conditional on independently linked genotype, exposure and outcome evidence.

## Independent response route — 11 December 2026

The owner authorises independent V01, V02 and T06 streams with shared source
and linkage conventions. `T06.host_response_admission` and
`T06.host_response_results` cover separately qualified cell, animal-host or
human-response datasets. These endpoints do not wait for a complete PGx
reference catalogue, an animal genome, a new clinical cohort or unrelated
methylation work. Each selected question still needs source/specimen identity,
biological independence, design estimability, appropriate method qualification
and its own prospective N0/N1. Do not overwrite the existing VenomSeq protocol.

Preserve host organism, tissue, donor/animal, repeated sampling and exposure
labels. A mouse host is not a venomous-animal specimen. A human cell line is
not a patient cohort; venom immunotherapy/allergy is not direct toxic
envenomation. No pooled cross-species causal effect or inherited susceptibility
claim follows from these independent data. Existing `T06.results` and
`T06.clinical_susceptibility_feasibility` retain their conditional linked scope.

## Scientific / governance boundary

The original genetic-susceptibility experiment has not started. Additional
public-source intake and independent response studies are authorised within
their specific admission gates; acquisition does not establish disease
inference. Any source-dependent
assertion requires independently verifiable evidence. Follow
`conductor/workflow.md` and Ponytail decisions.

## Inputs and dependencies

See [candidate dataset register](../../../research/datasets.md), [analysis
matrix](../../../research/analyses.md), and [journal
routing](../../../research/journals.md). This track's relevant studies and exact
eligibility must be qualified before use.

## Publication target

Primary Toxicon / Toxicon: X for toxin mechanism; clinical toxicology journals
only with human clinical outcomes.

## Exit criteria

- Venom data never mislabelled host omics; distinct genotype and exposure
  effects preserved.
- Quantitative validation evidence supports any stated interaction.
- No human susceptibility or therapeutic claim from unvalidated simulations.

## Stop conditions

Reassess overlapping publications through N0/N2; continue only with a documented
distinct contribution or justified replication. Stop if no worthwhile
contribution remains, source rights are unclear, validation samples are not
independent, the proposed inference is not identifiable, or simpler methods make
the extra complexity unnecessary. Record an honest hold rather than invent
evidence.

## Execution prerequisites

Use the task-level [dependency registry](../../dependencies.json) and [tracks
order](../../tracks.md). Admit this experiment's specific datasets and selected
method before execution, with actual workload qualification on the eligible
hosted route or documented approved fallback and a current N1 freeze. Optional
ports do not block a qualified reference route. The molecular,
pairing and identifiability requirements in this specification remain
independent gates.

## Conditional extension

Established pharmacogenomics as a clinical toxicogenomics reference.

Owner direction 6 December 2026:
[issue #117](https://github.com/edithatogo/rare-venomics/issues/117) and the
[bounded
plan](plan.md#6-december--upstream-pharmacogenomics-and-clinical-toxicogenomics-issue-117)
qualify upstream PharmCAT without a fork. Use established human
adverse-drug-response annotation as a technical/evidence benchmark; curated
chemical and venom reference metadata support source feasibility, not a
validated susceptibility prediction. Preserve the original scientific hold and
separate VenomSeq protocol. No toxin activity, binding or sequence-function
modelling, new perturbation, clinical treatment recommendation or deployment.
Scientific claims still require separately admitted, independently linked
genotype, exposure and outcome observations, actual workload qualification, and
N0/N1 under the current hosted-first policy.

The owner follow-up requires the [full resource
assessment](reference-resources.md), including all proposed toxinology
references and the wider ClinPGx ecosystem, with future clinical/reference-only
use, explicit limitations and per-source disposition. No resource integration or
scientific execution in this planning increment; only separately authorised
qualified consumers proceed. A held source is not a blanket prerequisite of
unrelated analysis.
