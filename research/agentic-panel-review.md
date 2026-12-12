# Agentic scientific evaluation workflow (v2)

**Owner-directed, 8 December 2026.** Apply this as the default internal review
procedure for all future evaluations in this repository, including prospective
N0/N1, cohort and method admission, results/N2, N3 submission-readiness and
material engineering changes. Read the [machine-readable workflow
contract](contracts/agentic-panel-review-v2.json). The existing Conductor and
central evidence standard remain authoritative; this is the repository's
execution procedure, not a second scheduler or a substitute for governance.

## Roles and review tasks

1. Role: R01 — clinical genetics

   Checks: Molecular eligibility, phenotype ascertainment, variant labels,
   source recruitment, participant/specimen/family relationships, control reuse

   Evidence: Original Methods and source-to-assay records, exclusions;
   distinguish observations from inference

2. Role: R02 — longitudinal epidemiology

   Checks: Age semantics/units, repeat collection versus repeat assay, age
   support, selection, confounding, reference comparability

   Evidence: Source-literal timing and verified linkage; no invented
   ages/trajectories or reidentification

3. Role: R03 — assay science

   Checks: Raw bytes/IDAT checks, technical controls, array/sequence platform,
   mask/coverage, independent assay QC, measurement error

   Evidence: Original archive and native assay receipts, method-specific
   thresholds and actual QC results

4. Role: R04 — biostatistics

   Checks: Estimand, full family, post-QC rank and df, multiplicity, dependence,
   uncertainty, winner's curse, frozen replication and robustness

   Evidence: Versioned protocol, design and full results including
   null/failed/held cells

5. Role: R05 — bioinformatics

   Checks: Code and dependency contracts, reference build, exact axes and
   measured features, complete result/missingness provenance

   Evidence: Actual commands, pinned references, numerical oracle, tested
   inputs/outputs and coverage

6. Role: R06 — reproducibility governance

   Checks: Reverse trace from claim to original bytes, frozen protocol, actual
   admission, environment, retained run; rights/disclosure

   Evidence: Read original evidence, compare hashes and actual exit outcomes,
   respect approved route

## Procedure

1. Bind the exact source, candidate tree, review scope, claims and declared
   acceptance criteria. Index actual result, complete tested family (including
   held, failed, unavailable and null cells), frozen protocol, admitted
   cohort/exclusions, original bytes/hashes, exact environment/commands and
   retained execution. Mark missing items explicitly.
2. Assign relevant reviewers separate read-only agent contexts; supply their
   role, source locator, access constraints and the same immutable evidence
   index. Each must independently inspect evidence and record granular
   observations, uncertainties, potential counterexamples, severity and action
   before seeing the synthesis. Do not disclose private inputs to an unapproved
   agent or service. Record actual model/version if exposed, run/tool
   identifiers, inputs and evidence references. If independent contexts are
   unavailable, label a single-model role simulation as such. Never invent
   reviewers or pretend it is independent peer review.
3. Cross-review the proposed interpretations: clinical eligibility versus assay
   units; QC versus biological validity; estimand versus actual design;
   selection versus independent replication; data/rights versus execution.
   Require evidence for disagreement and retain it. Do not average scores or
   treat consensus as truth.
4. Produce machine-readable findings using the required fields in the contract;
   also produce readable Markdown with finding IDs, observations,
   interpretations, corrective actions and decisions. Preserve role outputs and
   amendments; a resolved finding requires an actual repair/recheck evidence
   pointer. Mark an unresolved mandatory gate held rather than successful.
5. After material repair, repeat affected checks against the exact current
   candidate; after merge verify receiving main and actual outputs. For science,
   N1, post-QC admission and N2/N3 are separate. No self-approval, fabricated
   numerical evidence, new human routine code-review requirement, or automatic
   institutional/clinical/journal approval. Keep accountability with the
   investigator. No voting around a failed gate.

```mermaid
flowchart TD
 A[Bind claim and immutable candidate] --> B[Evidence index]
 B --> C[Independent discipline agent reviews]
 C --> D[Cross-review disagreements and challenges]
 D --> E{Mandatory evidence complete?}
 E -->|No| F[Hold affected claim; retain findings]
 F --> G[Repair or narrow scope]
 G --> B
 E -->|Yes| H[Record bounded acceptance]
 H --> I[Verify receiving run and preserve receipts]
```

A proportional engineering-only review can mark irrelevant scientific checks not
applicable, with reasons, but never count them as passes. This procedure is
invoked by agents from AGENTS.md and Conductor, not a newly installed autonomous
model service. Actual independent model orchestration must be observed when
available. The first [structured
review](qualification/agentic-panel-2026-12-08.json) is a transparent
single-model simulation based on retained bytes, not an independent multi-agent
run.

## Adversarial, red-team and devil's-advocate review

Before synthesis, each specialist returns the strongest plausible disconfirming
evidence and a concrete attempted falsification. Assign an independent
cross-disciplinary red team to attack claims, not authors, and a devil's
advocate to state the strongest competing scientific explanation. Challenge
source overlap, age/selection/batch/composition, coordinate and chemistry,
label/axis swaps, missingness, reference versions, multiple testing and holdout
leakage. Use authorized null/known-effect and malformed-input fixtures, not
reidentification or unauthorized access. Retain dissent, actual versus simulated
tests, outcome, strongest alternative, claim impact and repair/recheck. No vote
around mandatory gates. v1 receipts remain unchanged; v2 requires
adversarial_findings, strongest_alternative_explanation, attempted_falsification
and decision_impact. Investigator and legally required oversight remain
accountable.
