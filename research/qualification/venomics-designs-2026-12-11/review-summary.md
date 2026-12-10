# Independent review of the selected venomics designs

11 December 2026. This is a source, unit, measurement and design qualification.
It does not accept a fitted scientific result or freeze N1. The parent
[candidate summary](README.md) separates the independent streams and the single
demonstrated cross-stream join.

## Actual review contexts

| Authored contribution | Reviewer and scope | Retained record |
| --- | --- | --- |
| V01 | Separate `v02_design` context; longitudinal units, timing, aggregate definitions and reproducibility | [V01 review](v02/review-v01.json) |
| V02 | Separate `t06_design` context; animal replication, spectral measurement, complete feature family and executable replay | [V02/joint review](t06/review-v02-joint.json) |
| T06 | Root integrator, independently of the T06 author; original selected Methods/vendor evidence, code, all source pins, rank and contrast replay | [T06 review](review-t06.json) |
| Joint pilot | Separate `v01_design` and `t06_design` contexts; independent clinical XML/workbook reads, complete linkage, endpoint definitions and proposed family | [Clinical review](v01/review-joint.json) and [assay/design review](t06/review-v02-joint.json) |

These are actual separate agent contexts, not independent human peer reviewers
or different verified model families. One context can cover several relevant
roles; role labels are not additional reviewers. Root did not independently
approve its own joint contribution. Reviewers inspected evidence before this
synthesis. Exact file hashes and executed versus unexecuted challenges are
retained in the linked records.

## Findings that changed the candidate

- **Finding:** V01 48-hour boundary

  **Observation and consequence:** One patient was discharged exactly 48 hours
  after admission. Counts differ for `>48` and `>=48`; neither is full-window
  person-time.

  **Repair or disposition:** Reconciled the closed-endpoint count to 92,
  retaining 91 strictly beyond 48 hours; README, protocol and receipt now agree.

- **Finding:** V01 Australian population

  **Observation and consequence:** AVIP Methods concern public-hospital acute
  separations and exclude transfers and other care types.

  **Repair or disposition:** Narrowed the scope explicitly; do not pool with the
  separate AIHW period or the China cohort.

- **Finding:** Joint control identity

  **Observation and consequence:** Original Results say a captive-venom pool;
  Figure 3 describes a single captive animal.

  **Repair or disposition:** Source contradiction unresolved. Exclude Control
  from every selected animal and paired comparison; the captive-versus-culprit
  question remains held.

- **Finding:** Joint eligibility and endpoint semantics

  **Observation and consequence:** Eight-hour eligibility wording differs
  between Methods and Results. Clinical ages/gender belong to patients. Recorded
  unclottable blood is not independently established VICC.

  **Repair or disposition:** Preserve source-literal meanings and the
  eligibility discrepancy; do not reconstruct exclusions, animal traits or
  diagnostic values.

- **Finding:** Complete V02 family

  **Observation and consequence:** S2 has an Index plus 93 isoform sheets,
  although its caption says 92.

  **Repair or disposition:** Keep the observed 93-identity family; retain the
  caption discrepancy and avoid selecting only source-highlighted isoforms.

- **Finding:** T06 exact-input selection

  **Observation and consequence:** Initial code verified manifest pins but then
  globbed measurement files, permitting an unregistered matching-axis matrix to
  enter.

  **Repair or disposition:** Select only six verified measurement files and four
  series/GSM pairs; a private invented decoy is ignored. Root's repaired-source
  replay exactly reproduces the final receipt.

- **Finding:** T06 culture wording

  **Observation and consequence:** Metadata establish one deposited library per
  donor/condition/time cell, without independent culture replicate details.

  **Repair or disposition:** Replaced an overbroad culture description with
  recorded condition/time cells.

- **Finding:** T06 normalized values

  **Observation and consequence:** The first parser attempt incorrectly applied
  raw-count nonnegativity to the normalized NanoString export.

  **Repair or disposition:** Retained the failed attempt; preserve four finite
  negative normalized values and validate each scale correctly.

- **Finding:** Explicit lint scope

  **Observation and consequence:** Repository default Ruff discovery omits this
  research directory; a directory invocation therefore did not check these
  scripts. Explicit paths found import placement, lambda and formatting issues
  in V01/V02.

  **Repair or disposition:** Check all four scripts explicitly, repair without
  suppression or new dependencies, replay affected qualifiers and refresh exact
  review bindings. A zero-file invocation is not counted as a pass.

## Strongest alternative explanations and attempted falsification

The cohort may be selected by presentation, specimen availability and care;
irregular laboratory timing and discharge can create apparent trajectories.
The qualified first V01 question therefore concerns measurement ascertainment,
with same-time samples, censored results and follow-up records explicit. It does
not estimate antivenom effectiveness from those irregular observations.

The animal profiles are closed relative spectral signals. Technical duplicates,
peptides, genes, protein rows and 91 pairwise distances are not additional
animals. Direct reads and replays checked all 14 axes, family arithmetic,
measurement representations and the 93-isoform census. An animal-only question
and a clinical-linkage question using these same snakes are not independent
validation studies.

For the joint series, host factors, dose, time to care, selection and collection
route could explain a venom–clinical association. The clinical dictionary and
paired-axis checks do not recover those missing factors. The prospective family
retains all 13 groups, the recorded 8/6 endpoint and all pair-omission
sensitivities. The 3,003 conditional allocations were counted; the statistical
permutation implementation and association tests were not run.

For T06, full rank does not imply unconfounded biology. An actually checked
hypothetical batch identical to condition makes all selected donor-response
contrasts non-estimable. A different dataset, GSE334138, has observed
condition/collection-date confounding and remains held for the affected
adjusted contrast. Source measurements with fractional read allocations or
continuous normalized negatives are preserved rather than rounded or deleted.
The selected four-donor question is a finite-deposit descriptive benchmark;
unknown relatedness and processing batches limit broader claims.

## Bounded decision

The independently reviewed scientific contribution is coherent for source and
design qualification. Existing contradictory metadata and unavailable controls
remain attached to their specific claims. No reviewer vote, successful source
replay or full-rank matrix converts them into scientific admission.

Before fitting, freeze the selected protocol at N1 and qualify its exact
consumer, method, complete family and execution route. Repository registration,
native-hook/CI acceptance and receiving main are a separate delivery boundary.
The [proposed package](proposed-work-package.json) records the actual shared-path
ownership dependency; no canonical milestone state is changed by this draft.
