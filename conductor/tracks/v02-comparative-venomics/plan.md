# V02 execution plan

## First-study decision

Retain Irukandji as the first clinical application. The candidate comparison is
human phenotype by independently documented animal identification or life stage.
Proceed with public source and linkage feasibility; hold clinical analysis
until actual eligible observations, a defensible estimand and the relevant
method, institutional and device evidence are available.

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
| `V02.source_feasibility` | Reuse the V01 source register and the cited candidate papers. Identify available taxa, specimens, modalities, clinical outcomes, overlap and access conditions. | In progress: initial literature assessment recorded. Complete a bounded availability/linkage table with source identifiers, measurement type, linkage level, missing inputs and an explicit proceed/narrow/hold decision for one question. A catalogue listing does not count as file acquisition. |
| `V02.animal_evidence` | Qualify the selected animal/venom inputs at their existing source owner. Preserve identifiers, source versions, assay context, pooling, repeat measurements and uncertainty. | Pending: actual source receipts and reuse terms, independent biological units, selected-method QC and a defensible link to the chosen clinical comparison. Record unresolved links rather than filling them from species averages. |
| `V02.results` | Contribute animal and venom interpretation to the admitted V01-owned comparison; preserve the full analysis family and assess incremental information and uncertainty. | Planned: requires `V02.animal_evidence` and `V01.results` for the same identified question and frozen inputs. Reference its single N1 contract, results receipt, approved aggregates, null findings, deviations and N2. An unrelated V01 result cannot satisfy this milestone. Recheck N3 before any separately authorised submission. |

Statuses and prerequisites are maintained in
[dependencies.json](../../dependencies.json). Existing milestone objects and
the rare-disease critical path are unchanged. V01 retains clinical access,
record reconciliation and outcome ownership. A future nonclinical benchmark
must name its own applicable requirements rather than inherit an irrelevant
clinical or methylation gate.

## Reuse decisions and review

Ponytail full: use the existing catalogue, source receipts, identity conventions,
rights decisions, N0/N1 process, method qualification and release tooling. The
current consumer needs this scoped plan and a source table. It does not require
a downloader, database, model adapter, schema package, new workflow or separate
repository. Extend an existing capability only when selected source bytes show
a specific gap. Code and cleared metadata belong in Git; original scientific
data follow the existing storage and processing policy.

The README and new plan use Authentext's technical, academic and reasoning
editing routes. Preserve citations, identifiers, scientific qualifications and
the distinction between available evidence and proposed work. Independent
review must check source overlap, linkage versus measurement, ownership and
unchanged admission criteria as well as unnecessary complexity.

For this documentation increment, run the existing
`python scripts/check_contracts.py` and `git diff --check`; compare the existing
milestone objects with the base revision. Repository-required native-hook,
hosted strict/privacy/dependency and provider checks still apply before merge.
Record the observed revision and results in the integration PR. A passing
documentation check does not close any scientific milestone. Keep V02 open
until its scientific exit criteria pass; planning alone is not completion.
