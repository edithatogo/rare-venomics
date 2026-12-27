# T04 — task-level execution plan (future, not started)

- [ ] **T04.01 — activate E5 only if justified:** Complete dated N0/N1 novelty,
  journal and dependency checks. Confirm that admitted E2/E4 contrasts can
  support the intended study/disease holdouts. Freeze region/module estimands,
  outcomes, predictors, baselines, priors and splits. Record E5's role in the
  conditional P2 bundle under the [experiment/publication
  plan](../../../research/experiment-publication-plan.md); no standalone paper
  or delay to P1 is presumed.
- [ ] **T04.02 — receive effect and uncertainty tables:** Enforce the
  [specification](spec.md) and [focused backend
  audit](../../../research/methylation-backend-audit.md): exact IDs/named
  contrasts, declared effect units, correctly scaled ordinary or moderated SE,
  degrees of freedom, counts, design, missingness/estimability and complete
  feature universe. Reject unscaled design uncertainty as an effect SE. The
  historical sinmojito `lfcSE` finding is not a defect of the owner's
  MassDynamics-derived fork. Validate derived uncertainty against reference fit
  components and actual exports. Resolve shared-control/participant covariance
  and region/module uncertainty before fitting.
- [ ] **T04.03 — choose the smallest supported model:** Compare
  separate-disease, complete-pooling and simple partial-pooling models before a
  network/ontology prior. Prespecify how estimated SEs enter the likelihood. If
  ontology predictors are selected, compare molecular-only, ontology-only and
  combined inputs on identical holdouts, with release/predicate-bound features
  and source-removal ablations. Assess nuts-rs with an existing density/gradient
  provider; use Julia/Turing when it avoids substantial custom inference
  infrastructure. Analytic derivatives or existing num-dual/ad_trait are
  candidates when gradients are needed. No new sampler, PPL or universal adapter
  layer.
- [ ] **T04.04 — qualify inference:** Start with analytic normal-normal cases
  with fixed hyperparameters, then simulated small hierarchies. Check density,
  transformations/log-Jacobians, gradients, simulation-based calibration,
  posterior predictive behavior, divergences and uncertainty against an
  independent fixed reference. Compare distributions within Monte Carlo error.
  Two engines sharing the same incorrect density do not validate the model.
  Follow [backend
  qualification](../../../research/backend-replacement-policy.md).
- [ ] **T04.05 — enforce independent evaluation:** Run whole-study holdouts with
  overlapping participants, relatives and reused controls excluded from
  training. For leave-one-disease-out cold-start prediction, hide the disease's
  molecular outcomes in every study; document which predictors and knowledge
  edges remain independently available at prediction time. Freeze
  ontology/annotation releases before inspecting held-out outcomes; exclude
  outcome-derived edges and trace duplicated MONDO/HPO/GO assertions through
  aggregators to their primary source. Fit feature selection, normalization
  parameters, modules, embeddings and prior tuning using training data only.
  Label prediction using already observed effects as denoising, and do not score
  a phenotype prior against the same HPO annotations.
- [ ] **T04.06 — evaluate benefit and failure:** Compare predictive loss,
  appropriate interval coverage, negative transfer and abstention against the
  frozen simple and ontology ablation baselines. Report source coverage and
  changes from dropping broader/ambiguous mappings, phenotype priors or
  regulatory evidence where these were selected. Include held-out effect
  sampling error when scoring noisy observed estimates; use known-truth
  simulations for latent-effect calibration. Report uncertainty from the
  available independent studies/diseases and do not interpret tiny holdouts as
  general clinical validation. Retain the simpler model if it performs
  comparably; extra ontology terms alone do not establish benefit.
- [ ] **T04.07 — verify incremental refitting:** Jointly refit the same admitted
  evidence under permuted ingestion orders and check scientific estimands within
  prespecified numerical/Monte Carlo tolerance. If warm starts are used,
  distinguish computational acceleration from a changed posterior or
  order-dependent estimand.
- [ ] **T04.08 — optional derivative comparison:** Only if a defined model needs
  it, compare Enzyme with the qualified analytic/existing-library/Stan or Turing
  route while holding model, parameterisation, sampler, data and splits fixed.
  Require gradient/posterior agreement and whole-fit resource evidence,
  including compile/startup, memory and effective samples per second. Pin
  nightly and compiler settings. Stop this comparison if it adds no needed
  capability or would require compiler/framework work. Enzyme is neither an E5
  prerequisite nor standalone novelty; see [candidate
  audit](../../../research/rust-candidate-audit.md).
- [ ] **T04.09 — record actual local acceptance:** Use the [official GitHub
  Actions self-hosted runner](../../../research/local-development.md) on each
  relevant target OS/architecture. Retain source/workflow revisions, input
  hashes, toolchain, run URL, numerical/consumer results, timings, peak memory
  and failures/unavailable measurements. Do not treat a configured workflow,
  emulator or cloud-shell result as a completed local run.
- [ ] **T04.10 — decide the publication bundle:** Complete N2 after results and
  N3 before submission/transfer, refreshing novelty, journal fit and dependency
  retain/replace/remove/defer decisions. Combine coherent E4/E5/E6 findings
  under P2, retain a bounded validation as supporting material, reframe as
  justified replication or stop. Keep frozen N1 outcomes intact; do not
  manufacture a separate paper from a backend swap.

## Bounded implementation order

1. Batch / tasks: A: .01–.03, activate or stop

   Concrete input and action: Receive T03's effect/SE/df/identity/dependence
   tables and verify adequate independent study/disease holdouts. Write `n1.md`
   in this track with the actual target, loss, baselines, priors and evaluation
   splits; select the existing model/engine and its exact command.

   Output / pass criterion: Admitted local manifest plus a declared density and
   uncertainty convention. Hold if scaled uncertainty, independence,
   identifiability or enough independent evaluation units is unresolved. No
   model code before this decision.

2. Batch / tasks: B: .04, one smallest qualified model

   Concrete input and action: Implement only the selected density using the
   chosen existing engine. Leave one runnable synthetic known-answer/reference
   check next to that implementation; run it and the shared strict code gate.
   Test analytic fixed-hyperparameter cases before simulation/Monte Carlo
   comparisons.

   Output / pass criterion: Versioned synthetic fixture/reference and receipt of
   actual density/gradient/posterior checks. Failures return to the same bounded
   model; do not build a sampler or adapter framework.

3. Batch / tasks: C: .05–.07 / .09, frozen comparison

   Concrete input and action: Execute independent, complete-pooling and selected
   partial-pooling commands on the exact frozen folds; run calibration,
   negative-transfer, leakage, joint-refit order and actual-device checks.
   Record compile/startup separately from execution and unavailable resource
   counters explicitly.

   Output / pass criterion: Local `data/gold/t04-hierarchical/` predictions,
   intervals, diagnostics and comparisons, plus cleared receipt with source/data
   hashes and observed official-runner URL. Pass the predefined contract; retain
   the simpler baseline if the extension adds no supported benefit.

4. Batch / tasks: D: .10 / optional .08

   Concrete input and action: Execute N2 and choose the bundle. Consider Enzyme
   only if an observed required derivative limitation remains after the
   qualified model.

   Output / pass criterion: `n2.md` records retain / simplify / stop and the
   manuscript role; optional AD work has its own exact need and comparison
   before implementation.

All output paths above are planned. The future T04 owner receives actual T03
evidence before choosing a model; a synthetic pass does not qualify patient
inference or close official-device requirements.

## Receiving record

- Assigned owner: **unassigned**
- Branch / pinned head: **none**
- Data rights and checksum receipts: **not run**
- Exact tests / numerical baselines: **not run**
- Publication / ethics gate: **not assessed**
- Conductor disposition: **planned**

Before marking complete, link exact evidence and obtain the integrator's
receiving acknowledgement. Never infer completion from a document or synthetic
fixture alone.

## 9 December — concrete optional Reactant/Lux compiler consumer

The [CPU profile and exact synthetic analytic
reference](../../../research/qualification/accelerator-cpu-baseline-2026-12-09.json)
fixes an invented one-parameter normal-normal reference for T04.04: independent
y=(-1/4,1/2,3/4,0), SE=(1/2,1/4,1/2,1/4), prior N(0,1); known observation
variances only in this synthetic case. Posterior mean 10/41 and variance 1/41,
log kernel and exact gradient/Hessian checked at three fixed values using
rational arithmetic and independent central differences. No E2/E4 data. Reuse
existing smallest analytic reference and [Reactant's documented
backend](https://enzymead.github.io/Reactant.jl/stable/) for a separate pinned
Julia CPU compiler/AD test first. Before actual candidate execution, select
exact compatible Julia/Reactant/Enzyme versions, lock environment, inspect
licensing and CPU backend, predefine dtype and independent numerical error
criteria. Compare compiled density/gradient/curvature and posterior quantities
on the fixed reference; additional varied variance, prior and conditioning
fixtures and failure controls precede a broader comparison. Lux is optional only
for a scientifically supported predictor arm after linear/analytic baselines; do
not add a network to this scalar reference. CUDA/TPU only after CPU proof and an
actual costly eligible consumer with no silent dtype/device fallback. No Julia
runtime observed here, no Reactant/Lux execution, sampling, posterior
calibration, scientific admission or N1 freeze. Existing T04/E5
source/identifiability/independence and novelty gates are unchanged. Retain
failure and resource evidence under the same experiment envelope and reviewed
T09 publication path.

## Checking the inputs to partial pooling

The [shared T03 and T04 check][qualification-20261227] retains overlap
counts and disease comparisons by manifest position. Eligibility cannot
supply identifiable independent effects, validated covariance, calibrated
intervals or permission to pool. Keep the T03 and T04 gates separate.

[qualification-20261227]: ../../../research/qualification/hosted-qualification-receiving-2026-12-27/README.md
