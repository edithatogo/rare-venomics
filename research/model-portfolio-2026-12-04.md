# Foundation-model portfolio and sequential evaluation contract

Review date: 4 December 2026 (Australia/Brisbane). Owner direction: complete
MedGemma 1, compare its successors, then add TxGemma; reconcile AlphaGenome 2
and AlphaFold 3 with existing work. Inspected main
`586dc3409712ec124254b80223cf528051437f8b` and existing
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30#issuecomment-7401276678).
Open PRs #67, #76 and #77 use disjoint paths. This is a planning/contract
increment, not completed N0/N1, model execution or clinical acceptance.

## Portfolio disposition

1. Owner and milestone: V01.03 / V01.model_reference

   Candidate and decision: Reconcile original MedGemma 1 checkpoint and branch;
   repository main searches found no named implementation. Do not assume
   original checkpoint or prior results. Complete the structured-only,
   deterministic and MedGemma 1 reference on eligible evidence.

2. Owner and milestone: V01.03 / V01.model_successor

   Candidate and decision: Compare MedGemma 1.5 (intermediate) and MedGemma 2
   E4B (primary) on locked units. Consider 26B MoE only if meaningful and
   affordable. Separate matched general Gemma comparator, tool-use and
   quantisation arms.

3. Owner and milestone: V01.06 / V01.therapeutic_evidence_model

   Candidate and decision: TxGemma after the successor comparison: begin with
   grounded assessment of published treatment and safety evidence; a separate
   ordinary non-hazardous therapeutic safety benchmark is conditional on a
   supported task and independently verified labels. No drug/biomolecule design
   or experimental intervention.

4. Owner and milestone: V01.03 / V01.model_synthesis

   Candidate and decision: Comparative analysis, paired uncertainty, reviewer
   effort and N2. Include the therapeutic arm only if separately qualified;
   different endpoints are not pooled.

5. Owner and milestone: T05 / T05.regulatory_model_eval

   Candidate and decision: Existing AlphaGenome 1/2 human rare-disease
   regulatory model selection retained; no new implementation in T06.

6. Owner and milestone: T05 / T05.structure_context

   Candidate and decision: AlphaFold 3 only as conditional benign human
   rare-disease structural context; experimental references first.

7. Owner and milestone: T06

   Candidate and decision: Preserve existing conventional descriptive N1
   preparation and CellGemma skip for the inspected data. A newer model does not
   close a data or identifiability gap.

8. Owner and milestone: V02

   Candidate and decision: Reuse validated extraction contracts for documented
   taxonomic and clinical facts, with source-specific requalification; not
   molecular prediction.

## V01 clinical extraction: prospective evaluation sequence

1. Resolve the original implementation, exact model revision and original
   reference results, if any. Require the actual source receipt, source and
   institution-specific use terms, independent event/report identities and
   sufficient documented narrative information. If unavailable, continue the
   structured route or record a hold. Do not upload patient text to public
   infrastructure.
2. Freeze label definitions, annotation protocol, sampling, grouped
   event/study/source separation and acceptance thresholds before scoring.
   Use two independent annotators and adjudication; reserve evaluation cases.
   Distinguish reference documentation from clinical truth. Use the same
   allowed information for all models; preserve source spans, uncertainty,
   negation, temporality, attribution and abstentions.
3. Establish structured-only and deterministic reference methods, then the
   original MedGemma 1 checkpoint with immutable reference outputs. Freeze the
   reference before using successor results. No test-set prompt tuning or
   changing the denominator after results.
4. Compare the 1.5 and 2 checkpoints under a matched context and output
   schema; log model-specific templates and actual token counts rather than
   force an incompatible chat template. Separate common-context and expanded
   context evaluations. Where feasible compare the matching general-purpose
   Gemma reference. Use the full precision supported reference before a
   separate quantised comparison; no presumption of equivalence.
5. Evaluate optional read-only retrieval separately: no retrieval, fixed
   retrieved evidence, then native constrained tool use over the same approved
   evidence. Record retrieved document IDs, citation correctness, abstentions,
   errors and unsafe/unsupported tool attempts; do not allow arbitrary code,
   write actions or patient-system access. New source/context changes require
   a new version, not an overwrite of the frozen comparison.
6. Report field-wise precision, recall, F1, evidence entailment, false
   assertions, missing/abstained outputs, negation and temporality errors,
   grouped paired uncertainty, coverage, review effort, latency and peak
   memory. Freeze primary metrics and relevant error tolerances at N1.
   Report all registered comparisons including failures and nulls. Do not
   claim clinical validity or performance beyond the evaluated setting.

## TxGemma: distinct clinical safety/evidence task

The official family includes 2B/9B/27B Predict and 9B/27B Chat checkpoints.
Consider Chat only for retrospective grounded appraisal of published clinical
treatment and safety reports; Predict is conditional on a narrowly supported,
non-hazardous general therapeutic safety task with independent labels. Reuse
the same provenance concepts, not the extraction benchmark's estimand.
Audit overlap with Therapeutics Data Commons training; known training-task
benchmarks are technical replication, not independent validation. Compare
against established simple/task-matched references, including MedGemma for
clinical text where appropriate. No toxin modelling, compound optimisation,
molecular targeting, activity or binding prediction, therapy design or
clinical recommendation. If no supported independent clinical evidence task
exists, record benchmark-only/skip/hold. No 27B requirement.

## T05 model roles and rights

Retain the [existing genomic and cell-response
assessment](model-selection-2026-11-28.md).
AlphaGenome 2 adds cell-specific regulatory prediction; compare against the
earlier model and measured human rare-disease evidence only when eligible,
with the existing reference-build, mapping, condition and overlap rules.
Use predictions as fixed external interpretations under applicable terms;
do not treat them as observed methylation, fit models on restricted outputs,
or upload private data. The research API and newer cloud self-deployment are
distinct routes; no paid deployment, API credential or data transfer approved
by this contract. Prior qualified conventional methods remain primary.

AlphaFold 3 is not a regulatory or expression predictor. For a justified
benign human disease-protein question, first check experimental structures
and published annotations. If a distinct prediction adds value, require
independent experimental structural references, correct protein identity,
coverage, confidence and uncertainty reporting and applicable source,
institution, provider and device decisions. Predictions are not functional
assays or clinical pathogenicity evidence. Code and weights have different
terms; non-commercial weight/output restrictions and redistribution
conditions need explicit artifact-specific review. No structure or sequence
modelling of toxins, toxin interactions, or activity/design/optimisation.
No download, inference or new dependency is part of this increment.

## Versioning, readiness and implementation

Use the existing Conductor graph and one owner per path; no second scheduler.
For every analysis record immutable source/data hashes, evaluation-unit and
split manifest, annotation/adjudication revision, model identifier and resolved
weight/tokenizer/config revision and hashes where available, runtime/backend,
precision and quantisation parameters, prompt/schema/retrieval version, seed,
hardware/OS, code commit, run command, metrics/uncertainty and output hashes.
Unknown revisions or missing receipts are holds, not successful qualification.
Preserve output permissions and failed attempts. Retain N0/N1 before execution,
N2 after results, N3 before submission. This dated assessment is not an N1
freeze.

Existing [workflow](../conductor/workflow.md) and strict/native-hook checks
apply to each bounded PR. Use GitHub-hosted CI only for small offline/synthetic
software qualification; real weights and approved data require the applicable
trusted official device receipt. No publication, model transfer, model runtime,
clinical data admission or inference in this increment. No new dependency
before a concrete consumer. Reuse the existing artifact and evaluation
conventions; the existing numerical model-evaluation script is not an NLP
metric engine. Implement extraction-specific logic only when the actual
input/output contract and independently labelled reference justify it.

## Dated provider sources (accessed 4 December 2026)

- [MedGemma 2 release and model
  card](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card)
  and [technical announcement, 3
  December](https://research.google/blog/introducing-medgemma-2-our-most-capable-open-model-for-health-ai-developers/).
  Candidate gated checkpoints:
  [E4B](https://huggingface.co/google/medgemma-2-E4B-it)
  and [26B MoE](https://huggingface.co/google/medgemma-2-26B-A4B-it).
  Provider reports about 18 GB and 58 GB inference memory respectively in BF16;
  mixed-precision E4B about 4–5 GB. Verify actual device performance.
- [TxGemma model
  card](https://developers.google.com/health-ai-developer-foundations/txgemma/model-card).
  Health AI Developer Foundations terms and task-specific validation apply.
- [AlphaGenome 2
  announcement](https://deepmind.google/blog/alphagenome-2-deciphering-how-cells-read-dna-to-better-understand-disease/),
  [API source](https://github.com/google-deepmind/alphagenome),
  [self-deployment
  documentation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/open-models/alphagenome-2-self-deployed).
  Research only; retain existing terms review.
- [AlphaFold 3 inference
  repository](https://github.com/google-deepmind/alphafold3)
  and [model parameter
  terms](https://github.com/google-deepmind/alphafold3/blob/main/WEIGHTS_TERMS_OF_USE.md).
  Separate source-code, weight and output rights; no clinical approval.

## Receiving gates

Pending current-base native-hook replay, strict CI, privacy, dependency and
applicable provider checks, independent review and receiving-main verification.
Do not archive until those checks actually pass. The six appended milestones
are conditional; all original milestone objects and readiness states remain
unchanged. This plan does not make optional models mandatory for parent
scientific tracks.
