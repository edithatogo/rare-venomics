# T06.03: Optional compact dynamics evaluation

Decision recorded 17 December 2026: retain a compact state-transition model
or neural ODE residual as an optional comparison within [T06.03](plan.md).
The first requirement is a named host-response consumer and a question that
the simpler baseline does not adequately answer. This note installs no
model, performs no training and changes no scientific readiness. The
[specification](spec.md), [effective policy](../../policy/current.md) and
[dependency registry](../../dependencies.json) remain authoritative.

## Existing capability and consumer

The [received kinetic package][kinetic-package] supplies an offline synthetic
[analytic/RK4 and identifiability harness][kinetic] with an explicit
[method contract][method]. Reuse this independent oracle; do not build a
second solver or learn its exactly solvable system solely to add a model.
A prospective forecasting, missing-observation or model-discrepancy question
must explain what a learned comparator would test beyond the current method.

For any real longitudinal comparison, identify the existing measured
observations, biological units, time units, experimental conditions,
available inputs, prediction horizon and intended use. Cross-sectional
omics and generated trajectories do not supply missing kinetic evidence.
Observed exposure labels do not identify treatment effects or supply an
action-conditioned causal simulator. The completed finite-response studies
retain their own frozen scopes; they do not automatically admit this model.

This optional comparison retains its selected question's existing source,
method, N0/N1 and independent-validation requirements. It adds no gate to
independent host-response results, the Kabuki work or another stream.
Original genetic-susceptibility claims remain within their linked scope.

## Prospective comparison

1. Record retain / small extension / external method / defer at the actual
   consumer. Start with the selected mechanistic or analytic baseline. Add
   persistence or a simple state-space baseline only if it answers the
   chosen forecasting question. Retain simpler methods when they suffice.
2. Reuse the existing synthetic oracle and sparse/species-transfer cases.
   Its 1e-10 solver-agreement and moiety-conservation tolerances remain
   numerical checks. Define learned forecast accuracy separately before
   evaluation; a fit error is not solver parity and does not relax the
   accepted oracle tolerances.
3. Freeze observation and input contracts, split rules, horizons, uncertainty
   assessment and acceptance criteria. Group donor, animal, specimen or
   study observations as appropriate to the estimand. Report forecasting
   later observations within a trajectory separately from generalisation
   to independent trajectories. Adjacent-timepoint random splits establish
   neither claim.
4. If a compact learned residual is justified, retain the specified units,
   state constraints and relevant conservation relations. Bound fitting
   and solver work, preserve non-finite/unstable outputs as failures, and
   compare the identical measured endpoint against the selected baseline.
5. Report horizon-specific prediction and constraint errors, uncertainty
   limitations and negative results. Predictive accuracy does not identify
   biological parameters, validate species transfer or establish genetic
   susceptibility. Use the existing N2 proceed / narrow / hold / stop
   decision; no new scientific milestone is required for a model family.

## Bounded tests and acceptance

For any implemented comparator, preserve the oracle's analytical/RK4
agreement, conservation, sparse-observation identifiability and unverified
species-transfer checks. Additional tests follow the selected input and
model contracts: time-order/unit validation, non-finite values, absent
observations, trajectory grouping, a no-gain synthetic case and solver or
resource exhaustion. A fixed seed supports reproducible replay, not a
claim that every backend is bitwise deterministic.

The acceptance receipt must distinguish numerical qualification, predictive
comparison and biological admission. Synthetic outputs retain
`admits_real_cohorts=false` and `promotes_t06_results=false`. Keep the
existing Issue #117 guards: no personal genotype ingestion, clinical advice,
toxin activity/binding/design prediction, new perturbation or deployment.
No learned-model training, inference or performance result is asserted here.

## Runtime and resource boundary

Apply [language triage][language] and the [capability crosswalk][reuse].
Retain the current standard-library Python oracle. Prefer suitable existing
Rust solver/tensor capabilities, then Julia SciML; use a specialist Python
route only for a demonstrated missing capability. Identify engine, wrapper
and oracle separately. No dependency, general framework, service, model
download or new workflow is introduced by this note.

Keep the external service budget at USD 0. A future pilot must declare and
enforce fixed model-size, fitting, solver-step, wall-time and peak-memory
limits within free standard public Linux CPU execution before fitting.
Use synthetic or separately admitted public-hosted inputs only. Budget
exhaustion holds the optional model; it does not activate paid, larger, GPU
or self-hosted execution or block other admitted work. No CPU performance
is inferred from parameter count.

Record exact code/input/model identities, runtime versions, seed, splits,
actual commands, errors, wall time, peak memory and failed or held cases.
Source references below are not runtime pins or execution receipts.

## Architectural references and deferrals

[MoSim][mosim] uses rigid-body structure and neural ODE corrections to
predict robot motion; its [official implementation][mosim-code] is an
architectural reference. Borrowing structural equations plus a learned
residual does not qualify robot state assumptions or pretrained weights
for host response. No universal MoSim parameter count or CPU runtime is
established by this note.

[IRIS][iris] models image tokens and actions; [DIAMOND][diamond] predicts
pixels with diffusion. Both released game-model families are deferred.
DreamerV3, DayDreamer and TD-MPC2 agent deployments are also deferred:
no full reinforcement-learning loop or robotics/game checkpoint is selected
for the present scientific consumer. The [T05 evaluation][t05] separately
records the conditional cross-modal representation question and defers
V-JEPA and EgoAgent vision/motion weights. An architecture reference is not
a biological model, exhaustive literature review or permission to expand
the existing research boundaries.

[kinetic-package]: ../../work-packages/WP-T06-KINETIC-IDENTIFIABILITY-01.json
[kinetic]: ../../../scripts/t06_kinetic_identifiability.py
[method]: ../../../research/qualification/t06-kinetic-identifiability-2026-12-15/method-spec.json
[language]: ../../../research/language-dependency-triage.md
[reuse]: ../../capability-crosswalk.md
[mosim]: https://arxiv.org/html/2504.07095v1
[mosim-code]: https://github.com/sailab-ai/MoSim
[iris]: https://arxiv.org/html/2209.00588v2
[diamond]: https://arxiv.org/html/2405.12399v2
[t05]: ../t05-multiomics/world-model-evaluation.md
