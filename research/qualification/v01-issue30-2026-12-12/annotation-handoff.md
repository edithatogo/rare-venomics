# Remaining V01 annotation and linkage handoff

This is an execution-ready specification for the missing evidence, not an
annotation dataset, a frozen clinical benchmark or a request for a new
institutional determination. Current-use institutional authorisation is already
received. Keep the same approved source and processing scope.

## Required source-unit evidence

The responsible source custodian or qualified clinical reviewer must supply an
auditable, permitted mapping from source record to report and event, including
confirmed duplicates, uncertain matches, excluded records and reasons. A
de-identified person key is needed only for a question that depends on repeated
people. Do not reconstruct names or reidentify people. Preserve record, report,
event, person, specimen and care-contact units separately.

For each proposed source stratum, retain the evidence for hospital, lifesaving,
media or other reporting membership; sources may overlap. `HOSPITAL` is a care
setting, `RETRIEVAL` a transport field and `PATROL` a beach attribute. None alone
qualifies reporting origin, first contact, duplicate removal or a care pathway.
Keep publication-membership claims separate from geographic/period overlap.

## Independent reference and frozen evaluation

1. Select a source-specific question after clinical semantic QC. Define eligible
   records, reporting strata, event/report clusters and exclusions before
   splitting or viewing method performance. If the grouping needed to prevent
   leakage is unknown, do not label record-separated splits event-independent.
2. Use two independent qualified annotators and adjudication of disagreements.
   Record their relevant expertise, training, instructions, blinding,
   independent first-pass labels, agreement and adjudication history. An
   extractor's output, generated labels or its author's invented fixtures are
   not independent clinical reference annotations.
3. Retain literal source-field identity and exact span offsets, assertion
   (including negation and uncertainty), temporal relation, subject/attribution,
   clinical concept and mapping version. Preserve unresolvable ambiguity and
   explicit abstention; absence of a source statement does not mean absence of
   a clinical condition.
4. The current evaluator supports one nominated fact per document-field. Freeze
   a compatible selection rule; do not silently flatten multiple incompatible
   mentions. If a genuine multi-mention consumer is required, qualify the
   smallest supported extension before its benchmark rather than scoring an
   unsupported task.
5. Lock the event/report-separated evaluation set and its exact benchmark
   digest. Keep development rules, vocabularies and any model tuning outside
   that set. Prespecify field/source metrics, analysis family, uncertainty
   method and clinically justified error thresholds before execution. This
   handoff invents no acceptable false-assertion rate or clinical threshold.

## Reuse the existing implementations

- [Structured and literal baselines](../../../scripts/clinical_extraction_baselines.py):
  compare structured-only, deterministic literal and missing-only supplementation
  on the same eligible units. Explicit structured nulls remain distinct from
  omitted fields.
- [Exact-span evaluator](../../../scripts/clinical_extraction_eval.py):
  bind source units and group-separated partitions; report field TP, FP,
  FN, precision, recall, F1, omitted output, abstention and exact span/assertion/
  temporality/subject errors. Its whole-group deletion range is a descriptive
  sensitivity diagnostic, not a confidence interval. Source-stratified
  evaluation additionally requires independently justified reporting-source
  labels and a prespecified evaluation contract; it is not an existing
  automatic output of this scorer.
- [Run and asset identity](../../../scripts/clinical_extraction_run.py):
  retain immutable prompt, asset, runtime and output identities if an optional
  model comparison is subsequently admitted. Models are not prerequisites for
  validating the deterministic baseline.

Record actual annotation, adjudication and review time; include failed,
unchanged and adverse results. Compare additional correct information with
additional false assertions and review workload. Do not assume that more filled
cells or more model output improves clinical accuracy.

## Evidence needed to finish issue #30

Deliver the approved event/report mapping, independent annotation package,
and prospectively fixed extraction protocol. Complete the source-specific N0/N1
review and admission before executing a real-source extraction benchmark.
After execution, retain exact receipts and complete error, abstention and
workload results, then make the N2 proceed/narrow/combine/stop decision under
the existing policy. The
three Cairns studies' aggregate counts and the 265-to-1,081 source-key mapping
are useful inputs; neither substitutes for these missing evidence objects.

If the sources cannot support a defensible event-level or narrative question,
record that explicit scientific conclusion and retain the completed source
audit. Do not close the broader issue merely by calling a synthetic test an
independent clinical benchmark. No custodian enquiry, third-party message,
clinical deployment or journal submission is sent by this handoff.
