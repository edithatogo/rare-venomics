# V02 execution plan

## Initial Irukandji decision and current Bothrops scope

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
their own applicable admission. Do not count the shared comparison as two
studies.

The [initial source assessment](spec.md#initial-source-assessment) established
precedents. Its then-conditional fourteen-pair Bothrops benchmark has since
been qualified and executed, first for the original endpoint family and now
for the [four-endpoint extension](../../../research/analyses/venomics-clinical-completion-2026-12-13/bothrops-extension.md).
The latter has a separate actual prospective N1, all 52 comparisons, full
multiplicity/representation/case sensitivity and independent reconstruction.
It remains the same 14 pairs and a secondary observational analysis. The
Irukandji animal-identification comparison above remains a separate held
question; it is not resolved by the Bothrops result.

## Bounded sequence

1. Milestone: `V02.source_feasibility`

   Input and action: Reuse the V01 source register and the cited candidate
   papers. Identify available taxa, specimens, modalities, clinical outcomes,
   overlap and access conditions.

   Acceptance and current state: Complete for the [accepted and archived bounded
   increment](../../archive/v02_source_feasibility_20261129/index.md):
   nine-source availability/linkage table, four actual metadata-response
   receipts, offline replay and a narrow/hold decision. No scientific artifact
   or clinical dataset admission is implied.

2. Milestone: `V02.animal_evidence`

   Input and action: Qualify the selected animal/venom inputs at their existing
   source owner. Preserve identifiers, source versions, assay context, pooling,
   repeat measurements and uncertainty.

   Acceptance and current state: complete for the selected 14 culprit profiles,
   as received in the [first results](../../../research/releases/2026-12-11-venomics-first-results/N2.md).
   Other animal sources retain their own qualification. The historical [provenance
   follow-up](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
   corrects source interpretation. Its then-unqualified artifacts, reuse
   terms, biological units, method QC and clinical linkage describe that
   historical cutoff. The accepted 14-pair route supersedes those holds for
   its exact inputs; other sources still require their own qualification.

3. Milestone: `V02.results`

   Input and action: Contribute animal and venom interpretation to the admitted
   V01-owned comparison; preserve the full analysis family and assess
   incremental information and uncertainty.

   Acceptance and current state: complete for the same 14-pair V01-owned pilot,
   including the separately frozen 52-comparison extension. Its [results and
   reviews](../../../research/analyses/venomics-clinical-completion-2026-12-13/bothrops-extension.md)
   retain the single-cohort identity, full family, null findings and N2.
   Any new source or estimand requires its own applicable admission. An
   unrelated V01 result cannot satisfy a future comparison.
   Recheck N3 before any separately authorised submission.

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
cross-project reuse. A [dated V01
refinement](../../../research/literature/2026-11-29-v01-identification-refinement.json)
records genus-level identification in the Thai Morbakka report and the repeated
pain-description units in the later broad-group comparison. Neither source
supports a new named-species join or changes the clinical hold.

The [reconciliation
receipt](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
binds the amended register to its historical version and records the checks.
This was a bounded source task within animal-evidence qualification. At that
historical cutoff the broader milestone remained pending; the later accepted
14-pair route has its own completed qualification. For other selected sources,
qualify actual biological units and event-linked identification for the chosen
comparison.
An assembly parser becomes useful only when an actual official response and a
selected assembly consumer justify it; a catalogue-page join is not a byte
receipt.

### Taxonomic-context correction — 30 November

The [dated taxonomic
receipt](../../../research/qualification/v02-taxonomic-reconciliation-2026-11-30.md)
resolves the historical names *Alatina moseri* and *A. mordens* to accepted *A.
alata* using published morphological/genetic systematics and WoRMS name records.
Preserve original labels and locality; do not use synonym names as separate
species groups. A taxonomic mapping does not establish clinical culprit
identity, genomic specimen independence or equivalent venom across populations.
The V01-owned clinical comparison stays held; no new catalogue service, sequence
downloads or scientific method is required for this source correction.

## Reuse decisions and review

Ponytail full: use the existing catalogue, source receipts, identity
conventions,
rights decisions, N0/N1 process, method qualification and release tooling. The
current consumer needs a source table and repeatable checks on the four metadata
responses actually retrieved. The small [offline
replay](../../../scripts/venomics_metadata.py)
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
milestone objects with the base revision. The full strict suite and
repository-required
native-hook, hosted privacy/dependency and provider checks still apply before
merge.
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

### 7 December — bounded Darwin Core source-context preparation

Use the [official Darwin Core terms](https://dwc.tdwg.org/list/) and the
[MaterialEntityID term
definition](http://rs.tdwg.org/dwc/terms/materialEntityID).
The current terms list records the 13 October 2026 recommendation to use
MaterialEntity / materialEntityID instead of MaterialSample / materialSampleID.
A material entity is a physical object, not the digital record describing it;
an occurrence and an organism are distinct entities. The NCBI taxon identifier
and reported name are source taxonomic context, not an independently revised
taxonomy or proof of specimen identification. The selected taxonID definition
is versioned 2026-05-26.

The bounded [source-context function](../../../scripts/venomics_dwc_context.py)
reuses the exact existing V02 public metadata projection and parser. It
preserves source BioSample/BioProject identity, source taxon context and
the tissue, stage, sex and voucher literals without inferring materialEntityID,
organismID, eventID, occurrenceID, individual count, pool members, parentage
or human exposure linkage. Preserve the earlier Alatina source correction.
No DwC archive, raw source download, taxonomic reassignment or scientific
admission. The original metadata bytes remain unchanged. The first useful
DwC/OBIS package must wait for admitted source-supported physical and
event identities, the selected consumer's versioned schema, appropriate
measurement semantics, rights and validation.

Actual local receiving replay (Python 3.13.5, coverage 7.13.3):
the prior source [metadata
projection](../../../research/catalogue/v02/2026-11-29/metadata.json)
SHA-256 6b4b99816322f90523ddcf53356cdeff001b1e76828d02882965e1f5c2db1233
and Git blob 2e9f4cec236f89b42f99469a5fe864daa1c1f0de matched. The
existing parser blob 3545cf5d4e22d4eaaaddc463014e82461a67e67d matched.
After a missing-module RED, eight tests passed, 28/28 statements and 14/14
branches in the new function module. The real public source-metadata replay
returned eight metadata records and two source taxon identifiers, with null
independent-animal count and false admission. Deterministic sorted-key,
indent-two JSON with one trailing newline: 4,446 bytes, SHA-256
3c0b2c720b381ed71983b696656657a000d983f2b8fea6d7760f6f358a528293.
No output payload was committed. No new dependencies. Full hosted strict,
native-hook, independent review and receiving-main verification remain
required. This increment does not change the scientific milestones.

**Formatting-only successor, 7 December.** Hosted run
[47797719956](https://github.com/edithatogo/rare-venomics/actions/runs/47797719956)
failed solely at python-format. Retrieved artifact 16049727190 (191,813 bytes;
SHA-256 50e49e161d2d9e358658089ac0c4835e182524ba3b146c127c15b04dfcbd665d, ZIP
CRC pass), and its python-format.log identifies only the new context module.
Split the compared identity and URI into named locals; no changed projection
meaning. Actual local eight-test replay passed, 30/30 statements and 14/14
branches; exact output remains 4,446 bytes and SHA-256
3c0b2c720b381ed71983b696656657a000d983f2b8fea6d7760f6f358a528293. Local Ruff
executable unavailable; hosted format acceptance remains required. Preserve the
failed prior run.

### 7 December — Darwin Core context receiving record

The [bounded engineering
archive](../../archive/engineering_receiving_20261207/index.md)
records the final #142 receiving outcome for the unchanged #139 context
payload; #139 is superseded for delivery, not independently merged.
Original source bytes, formatting failure and deterministic replay remain
recorded above. The output contains eight source metadata records and two
source taxon identifiers, with independent-animal count null and scientific
admission false. Final-main checks passed for this bounded engineering
reception. V02.animal_evidence and the V01-owned clinical comparison remain
held on source-supported units/linkage, rights, method and their scientific
requirements; no physical specimen or human-exposure identity is inferred.

## 11 December 2026 independent animal stream

[WP-VENOMICS-SOURCES-01](../../../research/qualification/venomics-source-expansion-2026-12-11/README.md)
receives 33 original animal-source objects across six source groups/five study
contexts. Independent animal questions use `V02.animal_n1_admission` then
`V02.animal_results` ; the existing `V02.results` is reserved for a qualified
shared V01 question. Register exact specimen/pool units, assay evidence and
source QC before N0/N1; no human linkage is required for an animal-only
question. Bothrops provides 14 selected linked pairs as a possible joint
question, with its control unit still unresolved. Source availability and
storage do not complete animal-evidence qualification.

## 12 December bounded scientific use

The separate 2018 five-column Bothrops Table 2 replay now has complete exact
receiving: 160 group rows, 1,520 feature rows and 10 closures across both protein
blocks. The eight-chromosome Morbakka TPA source family has also been received
and compared with the existing PV family. Its SRR7983773 lineage is already
catalogued and adds no independent animal. Existing 14-animal results, linked
clinical scope, source uncertainties and parent milestones are unchanged.

[Aggregate results and limits](../../../research/qualification/scientific-use-2026-12-12/README.md)
and [source/result/review identities](../../../research/qualification/scientific-use-2026-12-12/receiving.json)
record this increment. Full source-derived outputs remain private.
WP-SCIENTIFIC-USE-06 owns repository receiving of this candidate; scientific
execution does not replace native-hook, hosted and receiving-main checks.

## Nine-animal source qualification, 13 December 2026

`WP-V02-CROTALUS-SOURCE-01` receives the
[Crotalus source crosswalk](../../../research/qualification/v02-crotalus-source-2026-12-13/README.md)
and primary-paper evidence for nine individual animals. The exact source
contract, initial narrower table-only interpretation, private relationship
projection, aggregate counts and independent reviews are retained together.
Multiple sequencing assays do not add biological units or human clinical pairs.

The next scientific consumer must freeze its actual count field, row grain,
aggregation and non-detection semantics before analysis. Technical-repeat and
raw-MS information is required when that selected question depends on it;
genetic unrelatedness certification is not a blanket source-intake condition.
Raw redistribution remains separately held on the received null-license
evidence. The existing trusted publisher receives reviewed metadata/code only,
with zero scientific consumers and no automatic analysis admission.

## 18 December — animal/venom GraphRAG layer and factorial tranche

- [ ] Complete Hugging Face backup (`T09.complete_dataset_backup`), represent
  animal/venom (`V02`) modalities as a distinct GraphRAG layer
  (`T08.layered_hybrid_graphrag`), and require verified linkage edges before
  cross-layer `venom_proteomics` factorial combinations run: see [the
  GraphRAG and factorial track][t08-graphrag-v02].

[t08-graphrag-v02]: ../t08-graphrag-factorial/index.md
