# GSE92866 paired immunotherapy description

This is a separate T06 allergy/venom-immunotherapy pilot, not an extension of
the natural-envenomation clinical cohort or the GSE287744 donor benchmark.
It belongs to `WP-VENOMICS-CURATION-02` and uses the already preserved original
GSE92866 matrix and metadata at Hugging Face revision
`5d6bc611a16e39b061c670f60611a05a3b187afe`.

## Fixed scientific question

Describe the submitted log2 expression change from before venom immunotherapy
to 12 months afterward in the 11 people with complete pairs. The unit is a
person, with two arrays per person. All 18,487 author-submitted features are
retained. The complete family, including null, discordant and influential
features, is reported. Other samples in the 59-array source are inventoried
but excluded from this prespecified paired question.

The [N0](t06/n0.json), [N1](t06/n1.json) and
[bounded search receipt](t06/n1-searches.json) document scientific scope,
previous uses and limitations. Independent scientific and execution reviews
are retained under `reviews/`. The actual protocol is anchored at an immutable
commit before any real expression effects execute; `freeze.json` binds it to
the consumer, wrapper, workflow, source manifest and reviewed dependencies.

## Measurement and interpretation

The source is an author-normalised RMA/BrainArray microarray matrix, already
on a log2 scale. Use submitted values directly. Do not apply a second log,
normalise again, filter features, impute, clip, round the input or infer counts
from these measurements. Exact submitted decimal values are subtracted at
high precision before conversion to the qualified floating-point summaries.

For each feature, retain the mean, median, minimum, maximum and range of the
11 paired changes, direction counts, and aggregate leave-one-person-out
minimum/maximum, maximum shift and direction stability. These are finite-source
descriptions and sensitivity checks. There are no p-values, FDR, population
confidence intervals, causal efficacy or germline-susceptibility estimates.
No participant-labelled derived expression table is selected for publication.

Original CEL headers confirm same-day scanning within each pair. Scan day is
nested within person and does not independently identify a between-day effect.
Scan order is imbalanced across visits, and unreported preparation batches
remain unresolved. Paired whole-blood composition has not been qualified.
The contrast therefore includes all biological, temporal and technical changes
represented by these samples. It does not isolate immunotherapy efficacy.

The dataset has prior published analyses, including a 2024 reuse found in the
fresh search. The intended contribution is a transparent, complete-family
reproducibility benchmark with explicit units and limits. No priority claim is
made.

## Execution contract

`scripts/venomics_vit_results.py` implements the fixed numerical consumer.
`scripts/venomics_vit_run.py` verifies the immutable N1 commit, exact reviewed
code and evidence, source sizes and SHA256s, trusted current-main execution
context and the actual strict CI result before calling that consumer. It uses
the existing public read and path-validation primitives. The workflow has no
publication token and does not upload original arrays or participant-level
derivatives as result artifacts.

The wrapper accepts exactly three reviewed result files:

- `feature-response.csv`: all 18,487 features and the frozen aggregate schema.
- `excluded-features.csv`: the complete exclusion ledger, header only when no
  feature is excluded by the frozen all-feature design.
- `receipt.json`: source/protocol identities, finite-family counts, explicit
  inferential exclusions and output hashes.

It creates an aggregate-only execution receipt, checks the full output schema
and exact feature universe, and rejects extra files, links, changed inputs,
unreviewed code or private-output claims. Failed gates leave a bounded receipt
and return failure. Source/publication and scientific status remain separate.

After an actual run, independent validation must check the complete feature
family, not a selected significant subset. N2 must retain previous-use findings,
unexpected patterns, nulls, exclusions and the same scientific limits. Eligible
results then use the existing trusted manifest publisher; an execution artifact
alone is not a Hugging Face publication receipt.

## Historical reproducibility

The first-results package remains unchanged at its recorded source revision.
Its whole-publisher-file pin intentionally rejects the later publisher URL
extension on current main. This new pilot has its own reviewed freeze and does
not relax or rewrite the old freeze. Running old source at its immutable
revision remains the supported reproduction route.
