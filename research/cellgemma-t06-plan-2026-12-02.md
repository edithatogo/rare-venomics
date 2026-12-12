# CellGemma and the T06 data gap

Assessment and plan: **2 December 2026 (Australia/Brisbane)**. Repository
context:
`f51059a5787a5366d27c50a47d0755ed11fc2e49`. This is a dated extension of the
[model assessment](model-selection-2026-11-28.md) and
[T06 feasibility plan](../conductor/tracks/t06-toxin/plan.md), not a completed
analysis-specific N0/N1, a new scientific stream or an execution receipt.

Continuation: the planning increment is [received and
archived](../conductor/archive/cellgemma_plan_20261202/index.md).
The [three-source metadata
assessment](../conductor/tracks/t06-toxin/feasibility.md#2-december-continuation--three-priority-source-manifests)
now records actual inventories, source-policy evidence and unresolved linkage;
its [response/hash receipt](qualification/t06-source-readiness-2026-12-02.json)
updates the initial availability statements below without admitting an analysis.

Latest continuation: the owner authorised bounded processed-input inspection.
The [input qualification](qualification/t06-input-readiness-2026-12-02.json) and
[T06 N0 decision](../conductor/tracks/t06-toxin/n0.md) now provisionally select
a
conventional VenomSeq reproducibility benchmark and **skip CellGemma prediction,
adaptation and quantisation for that consumer**. No released PLATE-Seq decoder
or
qualified whole-venom representation was established. Counts and selected
supplements were actually acquired for structural checks; the no-payload scope
statements below describe the historical planning increment only. General model
options below remain conditional for a different eligible future task.

## Recommended decision

Add **CellGemma as a conditional human expression-model candidate**. First
resolve a useful consumer and an admissible reference; then compare the frozen
model with conventional baselines and, if justified, one task-matched
alternative.
Keep T02 Kabuki replication on its existing critical path and V01 independently
scheduled. Apply the existing [capability
ownership](../conductor/capability-crosswalk.md)
and [N0–N3 protocol](novelty-priority-protocol.md).

There are three different questions:

1. Question: Does host genotype modify response to established envenoming?

   Present decision: Retain the T06 hold. No suitable joint reference was
   verified in this bounded source review.

   Evidence needed to change it: Within-study person–genotype–exposure–response
   linkage, covariates, permitted use and an adequate independent comparison.

2. Question: Can the original quantitative complement model make an identifiable
   genotype-by-exposure prediction?

   Present decision: Retain the stronger mechanistic hold. A clinical
   association dataset alone is insufficient.

   Evidence needed to change it: Measured variant functional effects, relevant
   active exposure, compartment/time-resolved functional observations,
   defensible kinetics and independent validation, as specified in
   [feasibility](../conductor/tracks/t06-toxin/feasibility.md).

3. Question: Can existing measured human injury or expression data support a
   narrower observational/benchmark question?

   Present decision: Prioritise source qualification. PXD041548 is the strongest
   identified clinical host-injury lead; existing RNA studies are separate
   conditional expression leads.

   Evidence needed to change it: Exact file inventories, biological-unit
   crosswalks, source rights, design feasibility and an incremental question
   beyond the original analysis.

These are alternatives to assess at N0, not three automatically approved
studies.
A smaller observational contribution may proceed only under its own accepted
question; it must not be reported as resolving the original genotype or kinetic
gap. Model-generated values and joins between unrelated cohorts cannot supply
missing joint measurements.

## 1. Address the T06 gap through source qualification

The accepted [28 November
assessment](../conductor/tracks/t06-toxin/feasibility.md)
already establishes why GSE261305 plus PXD003403 is insufficient. GSE261305 has
108 bulk NanoString kidney assays, not 108 genotyped people or single-cell
transcriptomes. PXD003403 is pooled venom proteomics, not measured exposure in
those people. Protein identity and relative abundance do not supply active
exposure, kinetics or a genotype-linked outcome.

### A bounded source decision

Use the existing T08/source-reconciliation conventions and the relevant V01/T06
owners. The next batch should inspect repository records and public manifests
for the candidates below, preserving publication–dataset relationships. It
should produce one dated receipt in T06 with:

- Exact accession/version, retrieval date, immutable record/file identifiers and
  available checksums; distinguish metadata read from payload acquired.
- Biological units and links: person, visit, specimen, assay, technical repeat,
  exposure evidence, clinical outcome, genotype and reference build where
  present.
- Timing and ascertainment: sampling relative to exposure/treatment/outcome,
  control origin, ascertainment and relevant recorded covariates. Do not infer
  species solely from antivenom choice or a syndrome label.
- A linkage-completeness assessment and reasons for missing/ambiguous links,
  reported as permitted aggregates. No individual-level join is inferred from
  matching pathway names or a shared disease label.
- Source-specific research, derivative/model-training and redistribution terms;
  applicable institutional/device requirements; whether the requested analysis
  can actually be reproduced from the available objects.
- A design decision: original association feasible, mechanistic question
  feasible, narrower observation/benchmark feasible, literature-only, or hold.

Prioritise the first three leads. Stop the initial intake batch after their
record/manifests and original methods have an explicit disposition, including
failed retrievals. Expand the search only if an unresolved named field has a
credible lead. A search with no qualifying hit means **not verified in the
examined sources**, not that no such dataset exists. If the joint reference
remains absent, retain T06.04's hold and record the narrower N0 decision; do not
spend the next batch building a susceptibility predictor.

### Candidate datasets and their actual contribution

These are source leads, not admitted analysis inputs. Public article
availability
does not establish an accessible complete dataset or permission for every use.
No patient/molecular payload was inspected for this plan.

1. Priority and source: **1. Human urinary proteomics, PXD041548**; [original
   study](https://doi.org/10.1371/journal.pntd.0012072)

   Published design / independent unit: 10 envenomed participants with selected
   stage-2 AKI, 10 envenomed without AKI and 10 healthy controls; two technical
   LC-MS/MS replicates per participant described in the study.

   What it could contribute: A narrowly specified observed host-injury
   association and complementary protein-level context at V01.

   What it cannot establish / next missing evidence: Follow-up confirms the
   project's CC0 declaration, 61-file inventory and checksum-list coverage.
   Person/specimen/group/technical-repeat linkage remains unqualified; no
   genotype or RNA. Selected groups do not establish prospective prediction.
   This is not CellGemma expression ground truth.

2. Priority and source: **2. VenomSeq, GSE126575 / PRJNA522424 / SRP185906**;
   [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575),
   [original study](https://doi.org/10.3390/toxins15070451)

   Published design / independent unit: 192 bulk assays in one human IMR-32
   cell-line context, now matched to 192 BioSamples, experiments, runs and count
   filenames; 25 venom-material labels plus controls.

   What it could contribute: An existing in-vitro expression benchmark if actual
   count semantics, independent-unit treatment and the selected model task
   qualify.

   What it cannot establish / next missing evidence: Paper/deposit replication,
   control and read-layout descriptions differ. One taxon label is genus-only.
   Numeric payload/QC and biological independence remain unqualified; 192 assays
   are not 192 people. Arbitrary whole-venom prompts are not a qualified
   CellGemma interface.

3. Priority and source: **3. Existing ex-vivo human skin RNA study, PRJNA855360
   / SRP384752**; [original study](https://doi.org/10.3390/toxins16060276)

   Published design / independent unit: Paper reports two skin donors with RNA,
   histology and protein observations. Archive now confirms 25 bulk RNA runs
   under one shared BioSample.

   What it could contribute: Small tissue-response case study after exact
   donor/assay/control/endpoint reconciliation.

   What it cannot establish / next missing evidence: No donor-to-library
   allocation is supplied by the inspected metadata; independent donors in the
   deposited RNA remain unknown. Exact FASTQ files/integrity and downstream
   admission are unqualified. No genotype or clinical validation is established.

4. Priority and source: **Reference only: OneK1K, GSE196830**;
   [GEO](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE196830), [cohort
   owner](https://www.cgfi.unsw.edu.au/our-research/onek-1k)

   Published design / independent unit: 982 healthy donors with PBMC single-cell
   RNA and SNP genotypes; expression and genotype subseries GSE196735 and
   GSE196829.

   What it could contribute: A real genotype–expression reference for an
   independently justified annotation/technical task.

   What it cannot establish / next missing evidence: No envenoming exposure or
   outcome. Joining this cohort to a venom dataset does not create exposed
   genotyped participants. Check CellGemma/HCA/CELLxGENE overlap and source
   terms, including no re-identification, before claiming independence or using
   data.

5. Priority and source: **Literature only for now: jellyfish PBMC study**;
   [paper](https://doi.org/10.3390/md23090358)

   Published design / independent unit: One exposed participant and three
   healthy controls, single-cell RNA.

   What it could contribute: Evidence map and a caution about cell counts versus
   participant counts.

   What it cannot establish / next missing evidence: No qualifying repository
   accession identified; no genotype, paired pre-event baseline or independent
   exposed cohort established. Do not assume raw data access from an invitation
   to contact authors.

6. Priority and source: **V01 lead: North-West China longitudinal snakebite
   data**; [article](https://doi.org/10.1038/s41597-026-08250-8), [Zenodo
   v1.0.1](https://zenodo.org/records/21861821)

   Published design / independent unit: Record describes 68 patients with
   repeated laboratory/treatment records and shifted dates.

   What it could contribute: Conditional clinical chronology/schema reference at
   the V01 owner. Metadata lists files/checksums and CC BY 4.0.

   What it cannot establish / next missing evidence: No genotype or omics; snake
   species not systematically identified. Neither CellGemma expression
   validation nor a joint T06 reference. No payload read or patient-data
   admission here.

7. Priority and source: **Clinical literature/reference lead: Australian
   Snakebite Project**; [ASP-20](https://doi.org/10.5694/mja17.00094)

   Published design / independent unit: Prospective clinical cohort with
   exposure assessment and outcomes.

   What it could contribute: Clinical endpoint/ascertainment context; a
   source-access lead only through an existing authorised owner.

   What it cannot establish / next missing evidence: No eligible downloadable
   participant/genotype dataset verified here. Publication is not a data-access
   agreement. No contact or new data collection is initiated.

The immediate useful result may be a well-supported **narrow/hold** decision.
PXD041548's proteomics and a separate RNA study can provide cross-study
biological
context, but their measurements cannot be merged into matched patient multiomics
or used as interchangeable labels. Kidney, blood, transformed cell line and skin
also differ in compartment, cell mixture and endpoint. Preserve those
differences.

## 2. What CellGemma adds, and how to evaluate it

### Verified model identity and training context

The candidate is
[google/cellgemma-e4b](https://huggingface.co/google/cellgemma-e4b)
at revision `6212145e0131d3744171739ea5232afc6aaa7c76`. The
[technical
report](https://storage.googleapis.com/deepmind-media/gemma/cellgemma-report.pdf)
describes a Gemma 4 E4B instruction-model starting point, 19,881 added human
HGNC
gene tokens, continued pretraining on CELLxGENE/HCA, multi-species scBaseCount
and WikiCrow, then supervised response modelling. The continued-pretraining
mixture is 45% CELLxGENE/HCA, 45% scBaseCount and 10% WikiCrow.

The response sources include Tahoe-100M, SciPlex3, Emerald Bay and LINCS L1000;
Norman, Nadig/Replogle and VCC2025 genetic perturbations; Parse PBMC and Dong
PBMC;
and TISCH2 clinical tumour cohorts. These are different contexts/modalities, not
a verified human envenoming training set. The report's roughly 564 million
source
profiles are not independent donors or a count of independent training outcomes.
Full-model supervised next-token training and assay-specific expression decoders
are not evidence that an arbitrary venom name, mixture, protein sequence,
genotype
or NanoString panel is a validated input. The released weights, vocabulary,
decoders and inference examples do not by themselves reproduce the entire
upstream training pipeline.

The release uses the approximately 4.5B-effective / 8B-total Gemma architecture
class. Its three BF16 weight shards total **15,461,140,028 bytes** (about 15.46
GB
or 14.40 GiB), before runtime memory, cache and any decoder. Effective parameter
count is not checkpoint memory. Pin the complete model/tokenizer/config and the
selected decoder separately. The author release labels weights Apache-2.0;
upstream data, derived data and any additional artifact retain their own terms.

### Smallest useful integration

Use the existing T06/T05 measured-response consumer and source/IO conventions.
The first real integration should consume one source-qualified expression
reference and emit predictions with model revision, input provenance, supported
gene coverage, failures and uncertainty in the existing local research output
area. Keep source measurements immutable and identify predictions explicitly.
Do not introduce a new database, common model service, custom kernel or model
port.

At the scientific N0/N1 decision, choose **one** supported task. A generic
representation/robustness analysis and a supported perturbation-response task
are different claims; neither defaults to forecasting an unseen whole venom.
If the released input contract cannot represent the actual question, defer
CellGemma for that question rather than inventing an unvalidated encoding.

Before implementation, specify the assayed gene universe, HGNC mapping/version,
duplicates and missingness, normalisation/control semantics, tissue/cell
context,
and whether the published decoder is applicable. A 770-gene targeted panel is
not a complete transcriptome; missing genes must not silently become zeros.
Cross-species pretraining does not qualify animal venom-gland prediction. V02
continues its own source/specimen work; this candidate's first consumer is
human.

The comparison should answer whether the model adds information on **observed
host response**, with error and cost visible:

- Freeze the reference and a conventional no-change/control or empirical mean
  baseline, with an appropriate linear baseline if the available design supports
  it. Select the simplest valid analysis at the existing method owner.
- Reserve independent donors/biological replicates and studies as appropriate.
  Technical repeats, cells and biopsies from the same person remain grouped.
  Any few-donor study supports a deliberately limited claim, not an inflated
  effective sample size.
- Audit overlap with model pretraining, adaptation and upstream evaluation,
  including accession aliases, reused controls and literature-derived features.
  Reproducing the author's benchmark is a technical check, not new external
  validation. Absence from one manifest is not proof of independence.
- Prespecify full-profile and response-sensitive endpoints, coverage/failure
  rate, uncertainty at the independent-unit level and compute cost. Keep the
  original task and measured reference separate from a quantisation comparison.
  Model agreement and attractive pathway narratives are not biological
  validation.
- Freeze feature selection, decoder fitting and tuning on development material.
  Do not tune on the reserved test data or replace missing clinical outcomes
  with
  generated ones. Retain negative transfer and unsupported cases.

### Fine-tuning decision

Fine-tuning is technically plausible because weights are released, but the first
comparison should use the pinned **frozen BF16 model** on qualified hardware.
If the output scale is the actual limitation, assess an appropriate small
task/assay decoder before changing the backbone. A decoder trained on another
assay is not automatically transferable.

Consider parameter-efficient adaptation only for a prespecified limitation or
incremental-benefit question, supported by eligible development data, enough
independent biological units and a reserved external reference.
Compare any adapted version with the same frozen and conventional baselines.
Count donors/studies, not cells, when assessing whether adaptation is
supportable.
The small two-donor or one-exposed-person leads do not justify a general
clinical
model. No toxin-specific training recipe, new exposure experiment or full-model
retraining is proposed. Quantised inference and quantised adapter training are
different engineering/scientific qualifications.

## 3. Other models and datasets: include only a useful comparator

There is no common benchmark here establishing a universal winner. Add at most
**one** task-matched alternative after CellGemma and conventional baselines have
a feasible consumer. Training atlases such as Tahoe/Parse and generated atlases
are resources with specific roles, not automatically independent validation
data.

1. Candidate: **PIE**;
   [v1.0.1](https://github.com/ArcInstitute/pie/releases/tag/v1.0.1), [Replogle
   cross-dataset
   checkpoint](https://huggingface.co/arcinstitute/PIE_replogle_xdataset)

   Why it is relevant: Explicit response probability, direction and magnitude
   using knowledge, control expression and training response evidence. A
   plausible first alternative if the chosen supported task concerns transfer to
   an unseen perturbation.

   Decision and limits: Conditional comparison, not venom-specific
   qualification. The named checkpoint trains on Tahoe/Jiang/ARC VCC25/Orion and
   evaluates on Replogle; those releases are not fresh external evidence.
   Separate non-commercial model terms from CC BY-NC-SA code. Local inference
   can reuse released assets; rebuilding knowledge embeddings may invoke an
   external API. Current upstream Python constraints require a separate
   compatible environment from this repo's Python 3.15.2 tools. Pin selected
   code/assets rather than mutable main.

2. Candidate: **State ST**;
   [v0.11.1](https://github.com/ArcInstitute/state/releases/tag/v0.11.1),
   [author overview](https://arcinstitute.org/tools/state)

   Why it is relevant: A supported perturbation transferred to a new human cell
   context.

   Decision and limits: Choose instead of PIE only if that is the actual task.
   Select one complete ST checkpoint and gene map; State SE embeddings are not
   the ST predictor. Do not claim arbitrary unseen-venom support. Model/output
   terms are distinct from the non-commercial code terms; qualify selected
   training-data obligations, including Parse where relevant.

3. Candidate: **scVI / scvi-tools 1.5.2**;
   [release](https://github.com/scverse/scvi-tools/releases/tag/1.5.2), [model
   documentation](https://docs.scvi-tools.org/en/stable/user_guide/models/scvi.html)

   Why it is relevant: Integration of genuinely observed single-cell RNA counts,
   where a batch/context problem warrants it.

   Decision and limits: A preprocessing/representation candidate, not a response
   predictor. No scVI conversion of bulk NanoString or bulk RNA. Compare with
   donor-aware conventional analysis and avoid treating a disease effect as a
   removable batch effect. BSD-3-Clause code; separately qualify
   data/checkpoints.

4. Candidate: **CellFlow v0.0.10**;
   [release](https://github.com/theislab/CellFlow/releases/tag/v0.0.10)

   Why it is relevant: Distributional single-cell modelling if cell-population
   distributions are the prespecified endpoint.

   Decision and limits: Defer unless that endpoint survives N0. MIT JAX
   framework, not a universal ready-to-use checkpoint; a new runtime/training
   requirement needs a real benefit.

5. Candidate: **Stack / Perturb Sapiens**; [author
   source](https://arcinstitute.org/tools/stack)

   Why it is relevant: In-context cell-state modelling and a broad generated
   atlas may help form hypotheses.

   Decision and limits: Watch only. Perturb Sapiens contains model-generated
   profiles, not new independent experimental observations. It cannot close
   T06's missing measured reference.

6. Candidate: **Existing methylation, coding/splice and regulatory shortlist**;
   [assessment](model-selection-2026-11-28.md)

   Why it is relevant: MethylGPT for an actual methylation consumer;
   AlphaMissense/Pangolin or a regulatory model for the corresponding qualified
   allele/locus question.

   Decision and limits: Retain existing priorities and overlap findings. These
   models do not supply genotype-linked envenoming outcomes. AG2
   API/client/output terms differ; restricted AG2 outputs must not become
   CellGemma training targets. Choose a local Borzoi-family comparator only for
   a real regulatory consumer.

Structure/protein models remain deferred to the existing qualified structural
consumer in the model assessment. A structure or interface score is not a
clinical
injury, neutralisation or susceptibility label. scGPT/Geneformer or another
large
embedding model need a specific advantage before adding another runtime. For
this
repository, source linkage and a simpler valid baseline currently have higher
priority than collecting foundation models.

## 4. Quantisation and GitHub Actions

### Could CellGemma be quantised?

**Yes.** The [official inference
guide](https://gemma.ai/models/cellgemma/inference/)
documents bitsandbytes 4-bit inference on a **16 GB T4**, while describing BF16
inference as requiring roughly **18 GB VRAM**. It explicitly presents the 4-bit
path for lightweight demonstrations and says accuracy has **not been formally
benchmarked**. These are upstream statements, not measurements on the owner's
device or proof of scientific equivalence.

Do not estimate a usable 4-bit model by simply dividing the BF16 download by
four.
The
[backend](https://huggingface.co/docs/transformers/quantization/bitsandbytes)
may quantise selected linear layers while leaving embeddings and other tensors
at higher precision; metadata, KV cache, activations, framework and
loading buffers also consume memory. Record actual peak GPU/host memory, disk,
context/batch settings and elapsed time on the intended device. No qualified
CellGemma GGUF/CPU performance claim is made here.

### Should it be run in Actions?

Use Actions for orchestration and software checks, with execution placed
according
to the existing [runner policy](local-development.md). A small quantised
checkpoint
does not change source rights or qualify a cloud lane for human-data analysis.

1. Route: **Standard hosted CI**

   Verified capability / limitation: Current public Linux runner: 4 CPUs, 16 GB
   RAM, 14 GB SSD and no GPU. The BF16 shards alone exceed that advertised disk
   allowance. Default repo cache is 10 GB in aggregate, so it is not an assumed
   full-checkpoint store.

   Recommendation: Keep PR checks to invented tiny fixtures,
   metadata/schema/gene-map/parser contracts, determinism and docs. No full
   checkpoint fetch or scientific inference on every push.

2. Route: **Official self-hosted Actions runner on a qualified device**

   Verified capability / limitation: The repo already selects this route for
   actual-device qualification; configuration alone is not a receipt. Own
   compute/storage cost and security remain.

   Recommendation: Preferred later route for an admitted BF16 reference and
   optional quantised comparison, after applicable source/institution/device
   gates. Cache immutable model assets on the research device under their
   rights. Run trusted reviewed revisions, not untrusted public PR code.

3. Route: **GitHub-hosted larger GPU runner**

   Verified capability / limitation: Current Linux GPU option: 4 CPUs, 28 GB
   host RAM, one T4 with 16 GB VRAM and 176 GB SSD. Published price is USD
   0.052/minute (USD 3.12/hour of billed runtime). Larger runners require an
   eligible Team/Enterprise Cloud organisation; this repo was observed under a
   personal account.

   Recommendation: Technically matches the upstream 4-bit demo target, not its
   BF16 reference. An optional generic demo/engineering qualification only if
   eligible, budgeted and permitted. Do not transfer the repo, activate paid
   compute or change scientific runner policy to obtain it.

Sources: [standard
runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners),
[larger
runners](https://docs.github.com/en/actions/reference/runners/larger-runners),
[pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing),
[cache
policy](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching),
[self-hosted
runners](https://docs.github.com/en/actions/concepts/runners/self-hosted-runners).
Prices/features are a 2 December source assessment, not an approved budget or a
promise of availability. Larger-runner billing applies to public repos too;
eligible included compute value and actual account terms must be checked when
selecting a runner. Quantising while loading may still fetch original full
shards.

### Qualification before adopting a quantised artifact

First retain a pinned BF16 reference and its validated input/output semantics.
Then, if memory/cost is a demonstrated constraint, compare one documented 4-bit
backend on the same permitted reference inputs, preprocessing, generation
settings
and decoder. Pin upstream revision, conversion/runtime versions and all
derivative
hashes; record mixed-precision exceptions. Predeclare tolerances from
development
data and the scientific task rather than inventing a universal percentage here.

Check valid gene-token output, coverage/failures, signed/ranked output agreement
and stability of the selected task endpoints, as well as actual memory/time.
Include variation from generation itself when applicable. A generic chat
perplexity or one successful load is inadequate. Agreement with BF16 establishes
only implementation fidelity; the separate measured biological reference still
determines scientific usefulness. Keep BF16 if the quantised result materially
changes interpretation or fails the frozen error/resource criterion.

Do not put model weights or human research records in Git history, standard PR
artifacts or logs. Existing Hugging Face use remains storage-only, with separate
rights for any derivative release. This plan adds no workflow, model dependency,
quantised artifact, runner registration or expenditure.

## 5. Execution batches and acceptance

Use existing owners and existing source/analysis receipts, not a second
milestone
system. Scientific execution owner remains **unassigned**. The current
integrator
can own this bounded planning/source-decision increment. V01 owns any resulting
clinical host-injury analysis and its N1/results receipt; T06 retains the source
finding and the separately held susceptibility question. V02 owns
animal/specimen
evidence and T07 numerical qualification. One writer
per path. No scheduling estimate is asserted before a real batch is run.

If B selects a descriptive protein or clinical question, omit C and E and use
the relevant conventional comparison in D. CellGemma remains deferred unless a
separate compatible expression consumer is admitted. The highest-priority
clinical data lead does not automatically become an expression-model study.

1. Batch: **A — source decision, T06.01/.02**

   Inputs and smallest work: Existing feasibility plus the first three candidate
   publications, repository records and manifests. Reuse current source
   conventions.

   Required exit evidence / stop condition: Dated
   rights/availability/unit/linkage receipt and explicit
   original/narrower/literature-only/hold decision. Complete the bounded
   metadata search even if no data qualifies; do not mark the parent scientific
   task complete.

2. Batch: **B — scientific choice, existing N0/N1**

   Inputs and smallest work: One source-qualified question, closest original
   analyses, model/data-overlap audit, independent reference and suitable
   device/method route.

   Required exit evidence / stop condition: Freeze the actual estimand,
   independent units, exclusions, controls, comparison, uncertainty, feature
   mapping, resource limits and proceed/narrow/stop criteria immediately before
   execution. If the question lacks an eligible model input or independent
   reference, retain descriptive work or hold.

3. Batch: **C — minimal model qualification**

   Inputs and smallest work: One named consumer and pinned upstream
   model/tokenizer/decoder with accepted use. Existing software checks and
   trusted device route.

   Required exit evidence / stop condition: An isolated compatible environment
   and smallest IO adapter only if needed; actual device receipt, model hashes,
   valid handling of unsupported inputs, baseline and BF16 outputs under N1. A
   generic demo does not complete scientific acceptance.

4. Batch: **D — incremental comparison**

   Inputs and smallest work: Frozen reference/baselines and admitted measured
   observations; at most one task-matched alternative.

   Required exit evidence / stop condition: Report uncertainty, overlap,
   failures and incremental information beyond the original study and simpler
   analysis. Add a decoder or adaptation only if its distinct question/data are
   separately frozen. Retain null/negative results.

5. Batch: **E — optional resource comparison**

   Inputs and smallest work: Evidence of a real resource constraint and the
   accepted BF16 reference.

   Required exit evidence / stop condition: One 4-bit comparison with actual
   resource and semantic/task fidelity receipts. Adopt only if the predefined
   tolerances and practical benefit hold; otherwise keep BF16 or stop the model
   addition.

6. Batch: **F — N2 and publication decision**

   Inputs and smallest work: Complete results from the accepted analysis
   families, current competing literature and source/term records.

   Required exit evidence / stop condition: Proceed, combine with the existing
   manuscript, benchmark-only, narrow or stop. Refresh N3 before any submission;
   this plan authorises no submission.

The paper-worthy contribution would be a defensible new observation, independent
replication or useful benchmark showing what the model adds and where transfer
fails. Merely running CellGemma, re-describing the original biomarker findings
or
quantising weights is insufficient. A carefully demonstrated null result can be
useful. With only one small clinical cohort or two tissue donors, keep
conclusions
descriptive and avoid a clinical susceptibility predictor. Follow existing
[manuscript bundles](experiment-publication-plan.md); one tool does not imply
one
paper. Select journal fit only after the actual question and evidence are fixed.

## Scope of this planning receipt

Public documentation, model/config metadata and original published methods were
reviewed. The CellGemma technical report was read; no model weights, raw
molecular
measurements or patient records were acquired, and no inference, quantisation,
fine-tuning, model performance test or scientific analysis was run. All
candidate
scientific inputs and actual-device outcomes remain separately unqualified.

The PR must record the exact three-file change, independent review, document
checks
actually run and current hosted/native-hook outcomes. A draft/API-authored
commit
is staging only; acceptance still requires the existing exact-current-base hook,
strict, privacy and applicable provider checks. This planning change neither
closes T06 nor changes source rights, N1 outcomes, other owners' work or CI.
