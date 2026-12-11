# V01, V02 and T06: scientific design qualification

11 December 2026, Australia/Brisbane. Implements the owner's four selected next
steps following the received source-acquisition package, PR #209, whose receiving
evidence was reconciled in PR #210. This candidate
establishes source-specific units, relative timing, measurement interpretation
and feasible comparisons before scientific fitting. It does not equate acquired
bytes, a full-rank matrix or a software check with complete scientific admission.

## Selected questions and actual work

| Work | Selected question | What was actually checked | Boundary |
| --- | --- | --- | --- |
| [V01 patient cohort](v01/README.md) | Recorded inpatient coagulation assessment after admission, with patient-level ascertainment rather than laboratory rows as the unit | Exact originals, workbook/CSV agreement, 116 patient keys, specimen and treatment relationships, within-patient clocks, post-discharge observations, same-time samples and censoring | Source-defined phenotypes and laboratory timestamps; no treatment-effect or confirmed-species inference |
| [V01 Australian aggregates](v01/README.md) | Published 2021–22 hospitalisation burden associated with venomous-animal contact, with an explicit denominator and definition audit | Received AIHW cells and published AVIP tables, category hierarchies, suppression, differing periods and inconsistent totals | Hospitalisation measures remain separate from people, clinical envenomation events and local hospital burden |
| [V02 animal comparison](v02/README.md) | Observed spectral-profile variation among 14 individual culprit Bothrops snakes | All 33 originals; specimen/pool register; two measurement representations; 93 isoforms; family arithmetic; explicit source-label corrections | Reference assemblies, pooled tissues and instrument repeats do not supply additional independent animals |
| [T06 host response](t06/README.md) | A donor-blocked, finite-deposit response benchmark in GSE287744 | All four candidate studies, sample axes, actual measurement values, donor/patient relationships, rank and contrast estimability, platform and batch discrepancies | Four reported donors, not 24 independent people; fractional abundance semantics and unreported batches remain explicit |
| [Joint V01/V02](joint/README.md) | Reproducibility and uncertainty of associations between 13 source spectral groups and recorded unclottable blood in the 14 linked pairs | All 224 clinical cells, all four matching S1 axes, clinical definitions and literal time conversion, external-reference conflict | One shared protocol; the captive reference is excluded and its individual/pool identity remains unresolved |

The code executed here performs acquisition-identity, structural, arithmetic,
timing and design checks. No new biological association, differential expression,
clinical model or treatment-effect estimate was fitted. Each selected protocol
is explicit about what has already been observed during qualification and what
remains prospective at N1.

## Independent streams and qualified joins

V01 owns patients, clinical events and aggregate burden. V02 owns animals,
specimens, pools and their molecular measurements. T06 owns donor/animal response
designs. The selected joint pilot links a measured culprit-animal profile to
its particular published clinical case. No cross-study join is inferred from
species, locality, gene names or a shared repository.

The V02 descriptive comparison and the joint pilot share the same 14 source
animals. They answer different questions but are not independent validation
datasets. The China cohort, Australian aggregates and T06 cultures cannot be
pooled into that linked case series. Shared tools and explicit mappings remain
reusable without changing biological denominators.

## Reproducible evidence

- [V01 unit, timing and aggregate receipt](v01/qualification.json) and
  [prospective protocol/dictionary](v01/protocol.json).
- [V02 specimen/pool register](v02/units.json) and
  [measurement receipt](v02/qualification.json).
- [T06 sample-design and estimability receipt](t06/design-qualification.json).
- [Joint case-linkage and clinical-variable receipt](joint/qualification.json).
- Source-specific N0 searches and read-only review records are retained in each
  component directory. Search coverage, unavailable records and source
  contradictions remain explicit.
- The [review synthesis](review-summary.md) records actual independent contexts,
  source contradictions, attempted falsification and repairs. The
  [evidence index](evidence-index.json) binds the final reviewed files.

The original source releases remain available at the received
[immutable Hugging Face
revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5d6bc611a16e39b061c670f60611a05a3b187afe).
The earlier reviewed AIHW projection has its own exact source identity, retained
in the V01 receipt. Patient-level and donor-level working projections are kept
outside the public repository; public receipts expose their hashes and
aggregate dimensions. Original downloaded scripts are not executed.

## Acceptance and next execution boundary

This candidate proposes acceptance of bounded unit/measurement curation and design
qualification while retaining unresolved claims. A selected scientific run
still needs the exact protocol freeze, its applicable measurement/method
qualification and complete output family. Missing optional sources or an
unrelated stream do not block a valid independent question.

The original full-strict baseline failed in this local environment, including
missing Rust/native tooling and incomplete Git history; the exact
[failed receipt](verification-baseline.json) is retained. Local source-check
success does not replace repository checks. The complete receiving candidate
must use the existing actual installed-hook hosted replay, required checks,
independent review and exact receiving-main evidence. Routine post-merge
observations stay with the PR under the existing Conductor workflow.

### Current integration dependency

The [proposed work package](proposed-work-package.json) records objective,
existing milestone IDs, disjoint writers and the observed ownership dependency.
It is not canonical registration or another readiness ledger. At the recorded
observation, draft PR #211 owns the serial handoff of the shared Conductor
registers. Scientific changes are confined to this new qualification directory;
the 104 paths in PR #211 and seven in PR #188 do not overlap it. The existing
spelling dictionary also receives one source-literal identifier entry, scoped
to the two affected response receipts. Its path was independently checked as
unreserved in both main and PR #211; original source labels remain exact.

The repository's existing work-package plan permits an isolated draft to run
hosted qualification while an explicit ownership hold remains. This candidate
therefore remains draft: canonical registration and merge require the documented
handoff, a fresh ownership/base check and the existing exact-tree receiving
gates. No user permission or new scientific oversight requirement is being
substituted for that integration dependency.
