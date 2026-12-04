# V02 execution plan

## First-study decision

Retain Irukandji as the first clinical application. The candidate comparison is
human phenotype by independently documented animal identification or life stage.
The [executed feasibility assessment](feasibility.md) narrows the next work to
source and linkage qualification and holds this clinical comparison. The
inspected sources do not establish adequate independent comparator groups and
compatible outcomes. Actual eligible observations, a defensible estimand and
the relevant method, institutional and device evidence remain prerequisites.

This is V01's existing clinical source question 4. V01 remains the clinical
analysis owner, with V02 responsible for the animal and venom contribution.
Qualify the animal inputs and selected method within one V01-owned N1 contract,
then record one results receipt covering both streams. These animal requirements
apply only to a question that consumes V02 evidence; V01's other questions keep
their own applicable admission. Do not count the shared comparison as two studies.

The [initial source assessment](spec.md#initial-source-assessment) establishes
scientific precedents, not a ready combined dataset. No first outcome or cohort
size has been selected, and N1 is not frozen. The fourteen-pair *Bothrops* study
is a conditional method benchmark if it resolves a concrete question about
representing or reproducing linked evidence. It does not automatically become
a second scientific project or permit patient-level processing here.

## Bounded sequence

| Milestone | Input and action | Acceptance and current state |
|---|---|---|
| `V02.source_feasibility` | Reuse the V01 source register and the cited candidate papers. Identify available taxa, specimens, modalities, clinical outcomes, overlap and access conditions. | Complete for the [accepted and archived bounded increment](../../archive/v02_source_feasibility_20261129/index.md): nine-source availability/linkage table, four actual metadata-response receipts, offline replay and a narrow/hold decision. No scientific artifact or clinical dataset admission is implied. |
| `V02.animal_evidence` | Qualify the selected animal/venom inputs at their existing source owner. Preserve identifiers, source versions, assay context, pooling, repeat measurements and uncertainty. | Pending. The [provenance follow-up](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md) corrects source interpretation; selected artifacts, reuse terms, independent biological units, method QC and a defensible clinical link remain to be qualified. |
| `V02.results` | Contribute animal and venom interpretation to the admitted V01-owned comparison; preserve the full analysis family and assess incremental information and uncertainty. | Planned: requires `V02.animal_evidence` and `V01.results` for the same identified question and frozen inputs. Reference its single N1 contract, results receipt, approved aggregates, null findings, deviations and N2. An unrelated V01 result cannot satisfy this milestone. Recheck N3 before any separately authorised submission. |

Statuses and prerequisites are maintained in
[dependencies.json](../../dependencies.json). Existing milestone objects and
the rare-disease critical path are unchanged. V01 retains clinical access,
record reconciliation and outcome ownership. A future nonclinical benchmark
must name its own applicable requirements rather than inherit an irrelevant
clinical or methylation gate.

## Source-provenance follow-up

The 29 November review corrects the Alatina adult/larval relationship and
separates its additional morphological voucher from the sequenced material.
It preserves the raw metadata literals, original hashes and documented
cross-project reuse. A [dated V01 refinement](../../../research/literature/2026-11-29-v01-identification-refinement.json)
records genus-level identification in the Thai Morbakka report and the repeated
pain-description units in the later broad-group comparison. Neither source
supports a new named-species join or changes the clinical hold.

The [reconciliation receipt](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
binds the amended register to its historical version and records the checks.
This is a bounded source task within animal-evidence qualification. The broader
milestone remains pending. Next, qualify a selected source's actual biological
units and the event-linked identification needed for the chosen comparison.
An assembly parser becomes useful only when an actual official response and a
selected assembly consumer justify it; a catalogue-page join is not a byte receipt.

### Taxonomic-context correction — 30 November

The [dated taxonomic receipt](../../../research/qualification/v02-taxonomic-reconciliation-2026-11-30.md) resolves the historical names *Alatina moseri* and *A. mordens* to accepted *A. alata* using published morphological/genetic systematics and WoRMS name records. Preserve original labels and locality; do not use synonym names as separate species groups. A taxonomic mapping does not establish clinical culprit identity, genomic specimen independence or equivalent venom across populations. The V01-owned clinical comparison stays held; no new catalogue service, sequence downloads or scientific method is required for this source correction.

## Reuse decisions and review

Ponytail full: use the existing catalogue, source receipts, identity conventions,
rights decisions, N0/N1 process, method qualification and release tooling. The
current consumer needs a source table and repeatable checks on the four metadata
responses actually retrieved. The small [offline replay](../../../scripts/venomics_metadata.py)
checks exact identities and projects selected fields through the existing Python
runtime and test discovery. The observed thesis/deposit distinction and shared
specimens justify these checks. It adds no network acquisition, dependencies or
workflow. Code and cleared metadata belong in Git; original scientific data
follow the existing storage and processing policy.

The README and new plan use Authentext's technical, academic and reasoning
editing routes. Preserve citations, identifiers, scientific qualifications and
the distinction between available evidence and proposed work. Independent
review must check source overlap, linkage versus measurement, ownership and
unchanged admission criteria as well as unnecessary complexity.

Run the targeted metadata replay tests, the replay against the actual responses,
`python scripts/check_contracts.py` and `git diff --check`; compare existing
milestone objects with the base revision. The full strict suite and repository-required
native-hook, hosted privacy/dependency and provider checks still apply before merge.
Record the observed revision and results in the integration PR. A passing
documentation check does not close any scientific milestone. Keep V02 open
until its scientific exit criteria pass; planning alone is not completion.

### 4 December — shared evidence extraction

If an admitted V02 source needs document extraction, reuse the V01.03
[comparison contract](../../../research/model-portfolio-2026-12-04.md) after
its reference is qualified. Validate the new source domain independently;
record source-reported taxonomy and clinical evidence only, with uncertain
identity retained. Do not duplicate the model benchmark or treat a model
assertion as measured animal evidence. No new structural, sequence-function,
toxin-design or activity-prediction workflow is introduced; the clinical
comparison remains held on the existing V02/V01 requirements.
