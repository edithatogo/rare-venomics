# Compact world-model evaluation decisions

Owner direction: 17 December 2026. The implementation belongs to the existing
Conductor system and [bounded temporal work package][package]. Canonical
milestone readiness remains in `conductor/dependencies.json`.

## Selected opportunities

### A07 operational evidence, A05 verification

**Smallest useful increment:** Offline chronological rate and transition
baselines
**Neural extension:** Optional compact recurrent predictor after stronger
prospective evidence

### T06.03 host-response methods

**Smallest useful increment:** Preserve the existing analytic/RK4 synthetic
reference
**Neural extension:** Conditional small neural ODE or residual for an
identifiable admitted question

### T05.03 cross-modal evaluation

**Smallest useful increment:** Preserve paired-data admission and grouped simple
baselines
**Neural extension:** Conditional JEPA-style cross-view predictor with matched
held-out evaluation

The [A07 plan][a07], [T05 plan][t05] and [T06 plan][t06] define the next actual
consumer, comparison, evidence and stop conditions. They do not create new
scientific milestones or put optional models on unrelated critical paths.

## Architecture and checkpoint decisions

### RSSM / DreamerV3

Relevant architecture for compact temporal prediction; defer training pending a
demonstrated gap beyond simple baselines.

### DayDreamer

Robot-learning system; no matching robot consumer or operational action-outcome
dataset.

### TD-MPC2

Latent control/planning method, not a drop-in RSSM; no current control
objective.

### JEPA / V-JEPA / V-JEPA 2

Consider the cross-view learning objective for admitted paired omics; video
checkpoints are not omics encoders.

### EgoAgent

Video and motion consumer absent; defer.

### Neural ODE / MoSim ideas

Consider a small learned residual only where an admitted dynamics question needs
it; robot motion weights do not transfer by assumption.

### IRIS

Image/action token simulation has no current consumer; defer.

### DIAMOND

Image diffusion simulation has no current consumer; defer.

Small parameter count alone does not establish training cost, CPU feasibility
or domain validity. Model weights trained on games or robot video do not supply
the repository's missing longitudinal, paired or intervention observations.
No model zoo, generic training service or reinforcement-learning policy is
added.

## Execution and evidence

The implemented A07 baseline uses the standard library and existing Strict CI
test discovery. The [qualification record][qualification] distinguishes local
execution, hosted verification and actual receiving evidence. The fixed snapshot
contains only one repository; its evaluation failures are concentrated in one
workflow, so apparent improvement cannot qualify a general world model.

Only free standard public CPU runners are in scope, with USD 0 external service
cost. Restricted human data retains its approved environment. Prospective
scientific work still needs source rights, identity, biological independence,
QC, estimability, frozen analysis choices and the applicable N0–N3 reviews.
No current result authorises automatic remediation, treatment recommendations,
new experiments or scientific milestone promotion.

## Primary architecture references

These references support architecture selection, not qualification on this
repository's data. Exact versions and licences must be pinned if a future
consumer actually selects one.

- [DreamerV3 implementation](https://github.com/danijar/dreamerv3)
- [DayDreamer implementation](https://github.com/danijar/daydreamer)
- [TD-MPC2 paper](https://arxiv.org/abs/2310.16828)
- [V-JEPA 2 implementation](https://github.com/facebookresearch/vjepa2)
- [EgoAgent paper](https://arxiv.org/abs/2502.05857)
- [IRIS paper](https://arxiv.org/abs/2209.00588)
- [MoSim paper](https://arxiv.org/abs/2504.07095)
- [DIAMOND paper](https://arxiv.org/abs/2405.12399)
- [Neural ODE example](https://docs.sciml.ai/DiffEqFlux/stable/examples/neural_ode/)

[package]: ../conductor/work-packages/WP-A07-TEMPORAL-BASELINE-01.json
[a07]: ../conductor/tracks/t00-assurance/temporal-evaluation.md
[t05]: ../conductor/tracks/t05-multiomics/world-model-evaluation.md
[t06]: ../conductor/tracks/t06-toxin/dynamics-evaluation.md
[qualification]: qualification/a07-temporal-baseline-2026-12-17/README.md
