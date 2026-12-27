# T05 — task-level execution plan (future, not started)

- [ ] **T05.01:** For E6, reconcile Sotos GSE191276 ↔ GSE191274 and ADNP
  GSE152427 ↔ GSE152421 through participant/specimen records and source tables.
  Complete N0/N1 with original-study and recent integration overlap, an
  answerable estimand and a frozen validation plan.
- [ ] **T05.02:** Separate genuinely paired participants from independent
  disease-matched RNA cohorts. Three Sotos methylation cases cannot support
  unconstrained individual-level network learning; use prespecified
  corroboration if justified. Without pairing, restrict to disease-level
  confirmation and do not calculate invented sample-wise correlations.
- [ ] **T05.03:** Select minimal interpretable cross-modal/regulatory baselines
  under the language policy. For adequately sized verified paired data, compare
  methylation-only, expression-only and combined models with participant/family
  holdouts and training-only mapping/module selection. For selected
  ontology/regulatory features, also compare molecular-only, ontology-only and
  combined inputs on the same holdouts, including a source-removal ablation.
  Freeze species/build/transcripts, MONDO/mechanism, Uberon/CL context,
  GO/Reactome families and SO/regulatory link semantics before scoring. Assess
  rsdeseq2 only for the chosen RNA-count estimand; use qualified specialist
  Python such as mofapy2 only when its model is needed and avoids
  reimplementation. Generic factorisation is not an equivalent substitution.
- [ ] **T05.04:** Only escalate to ATAC, proteomics or higher-order networks
  when an independently testable prediction requires them. Any E7 functional
  experiment has a separate feasible assay/governance plan; an observed
  methylation-expression association alone supplies no causal perturbation
  claim.
- [ ] **T05.05:** At N2 assess whether E6 adds independent information to E4/E5
  and should join the same P2 paper, remain supporting evidence or stop. Propose
  a separate metabolic/functional manuscript only for a distinct adequate
  contribution; review dependencies and complete N3 for any submission.

## Executable batches when this extension is selected

1. Order / tasks: A: .01 / .02

   Input and action: Resolve the named GEO/source participant–specimen relations
   and selected assay-specific rights through T01. Count biological people
   separately from technical/differentiation records. Freeze the clinical
   question, pairing class, mapping rules and held-out information in `n1.md`.

   Output / acceptance: Local `data/silver/t05-multiomics/pairing.tsv` plus a
   cleared aggregate receipt with source IDs and hashes. Verified pairs support
   paired analysis; unresolved/unpaired records permit only the separately
   justified disease-level design.

2. Order / tasks: B: .03

   Input and action: Receive the selected T07 assay/inference contracts and
   actual-device evidence. Name real backend commands before execution. For
   adequate pairing, run the three frozen baselines under participant/family
   holdouts; otherwise run the prespecified disease-level confirmation with
   frozen maps/modules.

   Output / acceptance: Local `data/gold/t05-multiomics/`
   estimates/uncertainty/evaluation tables and exact execution receipt. Pass the
   pairing, mapping, leakage and numerical contracts; no sample-wise correlation
   from invented pairs and no outcome-driven remapping.

3. Order / tasks: C: .04 / .05

   Input and action: Execute N2, test whether the additional modality supplies
   independent information, and decide combine / supporting evidence / stop.

   Output / acceptance: `n2.md` with evidence and publication role. Any new
   perturbation experiment or additional modality starts only after its separate
   scientific/governance decision; associations remain associations.

T05 need not wait for T04 unless it actually consumes that model. It waits for
its own cohort/pairing and selected-method gates; existing T01/T07 owners
resolve those missing receipts. Use the shared strict entry point for any
bounded code addition.

### Annotation consumers within T05.03/.04

Receive exact product/release/hash and mapping/coverage receipts under the
[shared resource
priorities](../../../research/resources-hosting-reuse.md#ontology-and-annotation-priorities).
HGNC/Ensembl establish gene/transcript identity; SO types sequence features;
Uberon/CL describe reported source or model context. Retain cell-line identity,
differentiation stage, tissue and original labels separately. An iPSC-derived
neuron is not an independent patient's brain measurement, and a broader term
does not resolve an unknown subtype.

Use EpiFactors for sourced regulator/complex classes and selected ENCODE/Ensembl
regulatory assets for the actual build/tissue/assay question. Preserve
proximity, overlap and supported target relations separately; test whether
regulatory information improves over the frozen proximity baseline. Where
justified by measured modalities, PR/UniProt add protein-form identity and
Rhea/ChEBI/HMDB add reaction/metabolite context. Open Targets, Monarch/MP and
KEGG remain conditional; no extra source or modality is a prerequisite without a
selected consumer. Keep evidence types and derivations in existing records,
using ECO/PROV-O where they answer an interchange need.

Group every modality of a participant/family in the same split. Freeze source
releases and outcome-derived edge exclusions; fit learned maps/modules only
within training folds. Retain primary evidence so repeated aggregator assertions
count once. Report coverage, calibration/uncertainty and negative transfer along
with incremental performance. For small/unpaired cohorts, use the prospectively
specified descriptive or disease-level corroboration; do not manufacture a
predictive claim or paired observations from ontology annotations.

## Receiving record

### 28 November optional model assessment

The [model selection and evaluation
decision](../../../research/model-selection-2026-11-28.md)
records AG2 as a conditional human regulatory interpretation arm, plus more
directly matched methylation, coding/splice and measured-cell alternatives.
The executed aggregate MethylGPT metadata audit places all 235 GSE97362 and 44
GSE116300 catalogue IDs in upstream test, with none in train/development; these
are not fresh external validation cohorts. Exact-ID absence for GSE218186 does
not establish biological independence. Model performance and checkpoint/device
qualification remain unrun.

Reuse this assessment within T05.03/.04 when there is a named eligible consumer.
Keep AG2 outputs outside learned feature matrices while its API output terms
prohibit ML training. Preserve measured methylation and frozen simple baselines;
require biological-unit overlap review and an independent reference before a
replication claim. No adapter, runtime, additional mandatory milestone or change
to molecular eligibility is introduced. T02 remains on its existing critical
path. This provider/source assessment is N0 input, not N1 or scientific
completion;
the receiving record below still describes the unexecuted parent track.

**Additional E6 lead:** qualify the later Kabuki neural-model RNA/ChIP
accessions GSE289159/GSE289158 only if a frozen blood-module question needs
them; see [dataset
limitations](../../../research/datasets.md#later-kabuki-neural-model-layer-rna-and-histone-chip-not-dna-arrays).
Histone ChIP is not a DNA methylation array, differentiation/technical
replicates are not independent donors, and GSE289158's direct file inventory
remains unverified. Existing histone–expression integration is prior art, not a
new result of this project.

- Assigned owner: **unassigned**
- Branch / pinned head: **none**
- Data rights and checksum receipts: **not run**
- Exact tests / numerical baselines: **not run**
- Publication / ethics gate: **not assessed**
- Conductor disposition: **planned**

Before marking complete, link exact evidence and obtain the integrator's
receiving acknowledgement. Never infer completion from a document or synthetic
fixture alone.

### 24 November source-record audit and incremental question

[Actual aggregate metadata
review](../../../research/experiment-publication-plan.md#executed-public-metadata-pairing-audit-aggregate-only):
Sotos companion RNA series contains six exact array/RNA titles (three cases and
three individual controls); pooled-parent array excluded from individual
matching. Confirm donor/specimen/timing/family and file/rights before claiming
pairs. Only a small prospectively defined directional/module or agreement
analysis is plausible at that paired size. ADNP SuperSeries contains 36 RNA and
57 DNA assay titles with differing naming conventions; obtain the
author-provided crosswalk, never align by order. No new individual-level output
produced. The source studies already integrate methylation and expression;
select a narrow incremental benefit against existing results and
methylation-only/expression-only baselines, or stop. Additional measurements on
the same participants are specifically desirable, but split/resample by
participant/family across every modality and source; model repeat/visit/tissue
where relevant. For unpaired cohorts/cell models use only prespecified
disease-level or cross-tissue corroboration, not invented paired correlations or
independent patient validation. The [additional source
leads](../../../research/datasets.md#additional-measurements-and-cohort-reuse--24-november-review)
include request-only human PBMC measurements, published organoid multiome and
public processed-only organoid lead; no data requests, new infrastructure or
mandatory extra layer. Existing T05.01–.05 and N1/N2 govern all work.

### 28 November — aggregate pairing readiness replay

The [source-readiness receipt](pairing-readiness-2026-11-28.json) records a
replay of the pinned 22 November catalogue: 125 distinct target assay
memberships across four subseries, 16 referenced successful historical request
receipts, no known participant IDs and no admitted datasets. Exact GSM sets are
disjoint across modalities, which neither proves nor excludes person-level
pairing. Historical response hashes were checked for presence and format, not
recomputed from newly downloaded source bytes.

The original Sotos paper describes simultaneous whole-blood DNA/RNA extraction,
strengthening the earlier six exact-title candidate links without certifying the
corresponding individual specimens or family/time independence. The ADNP
original paper explicitly names both GEO subseries, reports the study's consent
and ethics arrangements, and distinguishes 24 affected methylation participants
from 17 affected RNA participants within 43 affected individuals. Marginal
counts alone permit 0–17 affected pairs; this is not an observed overlap. The
earlier rights-register gap should be received by T01; no shared rights register
or other owner's paths are changed. The supplemental PDF could not be read
through the available source route, and the full catalogue file inventory was
not replayed.

Ponytail decision: reuse source-linked catalogue and the existing T01 admission
mechanism. Do not add a pairing engine, runtime, model, or new dependency
without an authoritative mapping and a named eligible consumer. No raw data,
personal-level linkage, model inference, N1 freeze or scientific task closure.
Keep T05.01–.05 open and all parent admission/device gates unchanged. This
bounded metadata/source assessment has passed independent review,
exact-current-base strict/native-hook checks and receiving-main verification.
See the [bounded archive
record](../../archive/t05_pairing_readiness_20261128/index.md) for the
subsequent file-listing replay, source limits and exact acceptance receipts; the
original receipt is retained unchanged. Archive integration is separately
qualified.

### 29 November — exact MethylGPT artifact boundary

The [MethylGPT artifact readiness
receipt](../../../research/qualification/methylgpt-artifact-readiness-2026-11-29.json)
pins
the v1.1.2 release assets, reproduces the pinned manifest checksum and the
entire ordered vocabulary checksum from its annotation table, and inspects the
actual loader and author-level licence. The default loader requires the full
documented 7.67 GB bundle; the disease-stage checkpoint is not an independently
loadable bundle through the unmodified public API. Release config/core/weight
transfers, dependency/device qualification and independent references remain
held. GSE228820 is a candidate technical reference only, not a qualified
independent cohort; retain clinical replication and all T05.01–.05 tasks.
Ponytail: prefer the upstream factor reconstruction comparison if justified,
before introducing any embedding or regulatory model runtime. Use the existing
official-device, source/admission and N0/N1 mechanisms; no new workflow,
dependency, patient-data processing, model download claim or publication.

The bounded #61 artifact-readiness increment is received and
[archived](../../archive/t05_methylgpt_artifact_readiness_20261129/index.md) by
the successor candidate; no pretrained-model/device/scientific acceptance.

### 29 November — bounded synthetic model evaluation

[Candidate implementation and execution
receipt](../../../research/qualification/t05-model-evaluation-candidate-2026-11-29.md).
Exact-ID reference and region coverage, training-only mean reconstruction,
matched
target error, explicit abstentions, declared group separation, masks and file
integrity are implemented and locally tested. The full HM450 reference was
received with a seven-ID synthetic vocabulary challenge; the true released
vocabulary intersection remains unrun. No EPIC or pathway coverage claim, no
actual core file, PCA/embedding fit, clinical effect preservation or N1. Use
the existing T01/T07 reference and biological provenance owners. The new
candidate requires its own independent and exact current-base hosted/receiving
gates before archiving. All five T05 parent tasks remain open.

### 4 December — conditional regulatory and structural interpretation

The [portfolio contract](../../../research/model-portfolio-2026-12-04.md)
makes the existing AlphaGenome 1/2 evaluation explicit in
`T05.regulatory_model_eval`, retaining the prior selection and rights rules.
`T05.structure_context` is a separate optional human rare-disease task:
prefer existing experimental structures; consider AlphaFold 3 only for
an eligible benign human disease protein and a justified independent
structural reference. Neither is a prerequisite of conventional T05
analyses or the original Kabuki study. No model execution, new dependency,
clinical validation or T05 admission is implied.

## 14 December — optional factor-core byte access resolved

The [static core inspection][rd-t05-core-20261214] records actual receipt
of the pinned 302,218,214-byte MethylGPT factor artifact with matching
SHA-256. The existing bounded inspector accepted the four NPY members,
shapes, types and numeric domains. The temporary artifact was removed;
no checkpoint was redistributed and no model was executed.

This resolves that historical byte-access gap only. Orthogonality, runtime
security, model execution, source independence and scientific qualification
remain separate. T05's conditional research plan and status are unchanged.

[rd-t05-core-20261214]: ../../../research/qualification/rare-disease-foundations-2026-12-14/integration-core.json

## T05.01–.02 — interpreting the 13 December BioSample audit

The [historical aggregate receipt](../../../research/qualification/t05-sotos-adnp-reconciliation-2026-12-13/pairing-reconciliation.json)
reported zero shared BioSample accessions for both cohorts. It found **no**
methylation accessions across seven Sotos and 57 ADNP GSMs. The RNA arms
reported 25 and 36 distinct accessions respectively. Neither intersection
can distinguish missing identifiers from disjoint sets. Treat overlap as
unknown, not as evidence of independent cohorts. The receipt is unchanged.

[WP-SYNTHETIC-GUARDS-01](../../work-packages/WP-SYNTHETIC-GUARDS-01.json)
corrects
future reports in a fresh output directory. Pairing schema v2 counts GSMs
with identifiers separately from distinct accessions. With incomplete
coverage in either arm, `shared_biosample_count` is null: observed matches
are a lower bound (`observed_shared_partial`), and no matches means
`unknown`. Only when every GSM has an identifier can the reported sets be
`observed_disjoint` or `observed_shared` with a full count.

These are identifier comparisons, not participant or specimen links. No
sample-wise inference is admitted. Resolve the source records or separately
justify a disease-level design under batch A. Synthetic checks do not
reevaluate sources, admit either modality or change milestone readiness.

## Receiving the public pairing and ontology refresh

The [read-only metadata mode][qualification-20261227] checks the same
four series and five OLS terms as the historical audit. For Reactome it
requires the exact human pathway `R-HSA-4839726` and the label
“Chromatin organization”. It ignores unrelated ranked hits and rejects
missing, conflicting or ambiguous identities. The pathway serves as a
reference. It cannot select a testing family after seeing outcomes.

Compare observed GSM totals against the earlier 7 and 25 for Sotos and
57 and 36 for ADNP. Investigate changes before interpreting coverage.
Retain unresolved pairing wherever the source cannot establish a link.
No sample-wise inference or participant release follows from a refresh.

[qualification-20261227]: ../../../research/qualification/hosted-qualification-receiving-2026-12-27/README.md
