# T05.03: Optional joint-embedding evaluation

Decision recorded 17 December 2026: retain a small JEPA-style cross-modal
predictor as a conditional comparator within [T05.03](plan.md). No neural
model has been trained, installed or scientifically qualified by this note.
The [specification](spec.md), [effective policy](../../policy/current.md)
and [dependency registry](../../dependencies.json) retain their existing
scope and authority. This candidate creates no additional milestone or
prerequisite for conventional T05 work or another stream.

## Consumer and admission

The candidate question is whether a learned representation adds useful
held-out information across measured methylation and expression modalities
beyond the selected interpretable baseline. The consuming study must select
one endpoint and a worthwhile incremental-information question before
choosing a model. A low representation-prediction loss is not that endpoint.

This proposed paired comparator requires T05.01/.02 to establish the actual
participant/specimen links and an adequately supported paired design.
Related accessions, shared disease labels and missing BioSample identifiers
do not establish pairs. Unpaired or unresolved cohorts retain the existing
disease-level route. Small cohorts do not become adequate for unconstrained
network learning by generating synthetic pairs or adding ontology features.

Static paired assays support a cross-modal information comparison. They do
not establish a temporal world model, biological dynamics or causal effects.
The selected study retains its own source, method, N0/N1 and independent
validation requirements; this note does not freeze a new scientific study.

## Reuse and experiment contract

Reuse the [cross-modal baseline harness][baseline] and its existing pairing
partition, participant/family holdouts and frozen mapping fingerprint.
The [received baseline package][baseline-package] is a synthetic engineering
qualification, not admission of the Sotos or ADNP cohorts.

1. Freeze the source identities, modality direction, endpoint, mapping,
   missingness treatment, grouping, evaluation metric and model-selection
   budget. Keep every modality from a participant/family in the same split.
2. Compare the selected conventional arms on identical held-out information.
   Retain null, molecular-only, ontology-only and combined arms where those
   inputs answer the selected question; do not give the neural arm extra
   information unavailable to its comparator.
3. Fit preprocessing, representations, target encoders and hyperparameters
   within training folds. Select tuning choices using an inner training
   split; never use evaluation targets to construct learned embeddings.
4. If justified, add one compact latent-target predictor. Report the
   downstream endpoint, uncertainty limitations, paired fold differences,
   negative transfer and resource cost alongside its representation loss.
5. Reuse the existing N2 incremental-information and E6 disposition rather
   than creating a separate paper or acceptance gate for the architecture.
   Retain / supporting evidence / stop remains an acceptable outcome.

## Bounded qualification before any real comparison

Retain the existing duplicate/missing-identifier, non-finite-input,
contradictory-pairing and participant/family leakage checks. For an actual
new predictor, add only tests needed by its new behavior: training-only
transform fitting, incompatible feature shapes, a shuffled-pair negative
control and a case with no incremental information. A shuffled-pair control
is invented or admitted benchmark data, never a repaired participant link.

Predeclare the comparison's prediction criterion before evaluation. A
synthetic pass proves the tested software contract only; it cannot promote
`T05.results`, admit cohorts or turn association into a causal claim.
No training, runtime or predictive-performance result is asserted here.

## Runtime and receipt

Use [language triage][language] and the [capability crosswalk][reuse] when a
real consumer exists. Reuse the present standard-library Python oracle;
prefer an existing suitable Rust implementation, then Julia, with a
specialist Python runtime only for a demonstrated capability need. No new
runtime dependency, service, model download or workflow is added here.

Keep the external service budget at USD 0. A future pilot must declare and
enforce fixed model-size, wall-time and peak-memory limits within free
standard public Linux CPU execution before fitting. Use only synthetic or
separately admitted public-hosted inputs. Budget exhaustion holds the
optional arm; it does not activate a paid, larger, GPU or self-hosted
fallback or block the conventional analysis. No CPU performance is inferred
from parameter count.

An executed candidate records code/input/model identities, runtime and
versions, seed, split and mapping identities, actual commands, full metrics,
wall time, peak memory and failures. Keep any synthetic receipt explicitly
non-promoting. Current readiness remains solely in the dependency registry.

## Architectural references and deferred checkpoints

The [V-JEPA implementation][vjepa] describes representation prediction from
video. Its [V-JEPA 2/2.1 successor][vjepa2] includes an 80M-parameter
V-JEPA 2.1 video encoder; that size does not establish omics suitability or
CPU runtime. [EgoAgent][egoagent] combines egocentric observations with
human motion. Their released weights are deferred, not selected omics
encoders. A JEPA-style assay comparator would need its own qualified inputs
and validation, not renamed video features.

Game, robot-control and diffusion-pixel checkpoints are also deferred; see
the [T06 dynamics evaluation](../t06-toxin/dynamics-evaluation.md).
These links establish architectural provenance, not a pinned dependency,
reproduction, exhaustive literature review or source-rights decision.

[baseline]: ../../../scripts/t05_cross_modal_baselines.py
[baseline-package]: ../../work-packages/WP-T05-CROSS-MODAL-BASELINES-01.json
[language]: ../../../research/language-dependency-triage.md
[reuse]: ../../capability-crosswalk.md
[vjepa]: https://github.com/facebookresearch/jepa
[vjepa2]: https://github.com/facebookresearch/vjepa2
[egoagent]: https://arxiv.org/html/2502.05857v3
