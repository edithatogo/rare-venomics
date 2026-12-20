# GLiNER title recognition pilot

This continuation belongs to WP-ASSURANCE-01 under A07 and A05 and follows the
[decision-support contract](../../repository-decision-support.md).
The deterministic observer remains independent and reports zero model calls.
The optional runtime produces a separate advisory receipt.

## Pinned execution

The [model contract](../../../conductor/triage-gliner.json) binds the Apache-2.0
[GLiNER2.5-small model](https://huggingface.co/fastino/gliner2.5-small-v1) at
revision b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b.
All five required assets are size and content verified. The weight SHA-256 is
4ee982787ace270d4bf15dbcb28ced38e0aa201372347114ceedd6336055de2b.
Ordinary files use Git blob identities. The weight Git blob identifies its
LFS pointer, not the weight payload.

The [optional runtime](../../../tools/triage-gliner/README.md) uses GLiNER2
2.2.0, a transitive hash lock and Python 3.12. Core verification retains its
existing Python 3.15.2 environment. Verified local assets and offline loading
avoid the upstream model-ID loader's separate tokenizer-revision path.

The [workflow](../../../.github/workflows/a07-gliner-shadow.yml) uses a free
standard Ubuntu runner, read permissions, two CPU threads and a 15-minute
limit. PR and receiving-main executions evaluate the reference. The existing
A07 weekly schedule and manual gliner-shadow mode call it in observe mode.
There is no additional schedule, paid service, GPU request or model API.

## Input and output boundary

Inputs contain at most 100 public issue or PR titles, each at most 4,096 UTF-8
bytes. Bodies, comments, clinical narratives and CI logs are outside this pilot.
The model identifies tools, dependencies, workflows, errors, package identifiers
and versions. Classification uses the existing 17 area/kind labels.

Label score 0.8 and entity score 0.5 are provisional thresholds, not calibrated
probabilities. Abstention is explicit. Span integrity establishes source
containment, not semantic correctness of the entity type.

Public receipts contain controlled IDs, labels, scores, entity types, offsets,
digests and measured resources. Titles and literal extracted strings remain
temporary inputs and are excluded from the report projection. The hosted
workflow captures the inference process's complete stdout and stderr, including
native finalization, in its temporary input directory. Those diagnostics are
not printed or uploaded; failures expose a fixed message. Only the separately
validated report directory enters artifacts and the job summary.
The runtime has no label writer, closure, dispatch, merge or milestone API.

## Development reference

The [reference](reference.json) contains 20 real public items: three issues
and 17 PRs. One independent agent annotated them, then the integrating agent
adjudicated all title/proposal pairs before candidate model results. Both
passes and baseline-code exposure are disclosed. There is no human review
or held-out validation. Eighteen label sets and one explicit abstention are
scored; PR360 remains an explicitly excluded ambiguous track-range case.

Fourteen conservative title families support future grouped partitioning.
This purposive development set has no positive examples for T06, T08 or T09.
Agreement cannot qualify unattended labels or establish model superiority.
Simpler rule improvements remain a competing explanation. A larger independent
grouped holdout and qualified writer controls are required before label writes.

Most cases are closed historical items. Their states are preserved; the
comparison reuses the observer's title patterns without its open-item filter.
Every eligible reference remains in both methods' denominators. Undefined
metrics remain null, and unresolved annotation is not a negative.

These are retrospectively observed current titles, not original triage-time
text. IDs, title digests and timestamps bind each case. An older snapshot or
changed title, identity or state fails evaluation and requires explicit review.
When an issue update advances only its metadata timestamp while the exact title
and identity remain unchanged, the report records both timestamps without
changing the frozen reference or labels. This accommodates body or dashboard
updates that do not change the title-only comparison. A supplied snapshot does
not independently prove current provider freshness. No raw title corpus is
committed. Span quality has no adjudicated reference in this pilot.

## Integration and evidence

Preparation used PR367 head 543315ea9301c46a44371f154f4f2eee1b636953.
It then merged at 667667dccb4d8f0466f816364540aaa9dd173aba. Both trees were
verified identical: b222c79197bca5f940366bcbd4d918ac3adc373c.
This continuation targets main and needs its own receiving evidence.

Required pre-edit baseline attempts failed because native tooling and initial
context-engine setup were missing; the limma checkout also encountered a TLS
trust failure. The native hook and exact scanner were installed. Subsequently
the execution environment disconnected and changed its available filesystem.
The contribution was reconstructed and staged using the authorised API route.
Earlier local passes apply only to their tested bytes and do not qualify
reconstructed content. Actual installed-hook replay on the exact current-base
merge tree and full hosted checks remain required.

Resolution, installation, inference, quality measurement, protected receiving
and scientific admission are separate outcomes. Use actual run receipts and
PR checks for execution and receiving state. The wider Assurance package and
A07 milestone remain open. Only title classification/extraction enters this
pilot; other planned semantic capabilities retain their existing gates.

## Current qualification observations

The [adapter receipt](adapter-qualification.json) records 20 passing tests on
Python 3.12.16 and 3.15.2, clean Ruff/Pyright checks, 332/333 covered statements
and 57/58 covered branches. The frozen reference is unchanged; the live join
records the dependency dashboard's later metadata timestamp while its exact
title and identity match.

The [runtime receipt](../../../tools/triage-gliner/resolution.json) records
25 passing tests, clean Ruff/Pyright checks, 292/294 covered statements and
119/122 covered branches. The clean 48-package CPU installation, dependency
consistency, actual loader import and all five model-asset checks passed.
Two real evaluation attempts ended in SIGKILL and produced no report. The
second used hosted thread settings and reached a measured child maximum RSS
of 1,085,492 KiB. Its execution stage and kill cause remain unknown; this is
not a successful-model memory measurement. No accuracy or latency claim
follows from these attempts.

[Independent source follow-up](review-followup.json) checks the unchanged-title
metadata handling, shared observer helpers and complete-process Actions
diagnostic capture. [Native output probes](runtime-native-output-checks.json)
confirm that the earlier buffered-libc counterexample no longer reproduces
and that descriptors, logging and environment are restored on tested failures.
The original findings remain in the earlier review receipts.

PR369 merged at 518c9b7f9229a1efb469035cc8e3037a2be3e794. This candidate
preserves its pull-request read scope, manifest obligations and visibility
receipt. All 45 focused adapter/runtime tests passed together on Python
3.12.16 after the local reconciliation.

The [integration attempt](integration-attempt.json) retains the subsequent
native-hook failure and executor loss. Staged secret scanning found no
secrets; the privacy scanner reported three advisory matches in tool resource
measurements and no blocking findings. The full native check did not pass.
A Rust compiler process was killed, and the executor went offline before a
complete result could be recovered. The repaired candidate was then preserved
through the authorised API staging route.

Full current-base native-hook and hosted checks, completed model comparison
and receiving-main verification remain required before delivery.

## 20 December — hosted result and score diagnostics

The [18 December hosted evaluation][completed-comparison] completed model
inference at source `d2ebb02f5ca976fc031a822063255a2d9ccc7ff2`. Its receipt
binds the model assets, runtime lock, source and input digests. All 20 titles
were processed; the same 19 adjudicated development cases were scored and
PR360 remained excluded. The model abstained on all 19 at the unchanged 0.8
advisory threshold. The rule baseline exactly matched 17 of 19, with micro F1
0.972222. These observations supersede the earlier incomplete-comparison status;
the SIGKILL attempts and failed native-hook observations remain retained.

Measured CPU execution used 11.037385 seconds for model loading and
13.866065 seconds for inference plus projection. Process-wide maximum RSS was
1,107,732 KiB. These measurements are for that execution, not a general
performance or operational-accuracy claim. Human review and held-out validation
remain absent, and entity accuracy remains unevaluated.

Inspection of the exact [GLiNER2 2.2.0 decoder][classification-decoder] identified
a diagnostic loss. Its multi-label decoder returns a highest-scoring fallback
when nothing reaches the requested cutoff, but the prior runtime discarded
that score before reporting. The all-abstention result therefore did not retain
the score distribution needed to distinguish plausible explanations. The
current call uses the supported classification API and a classification-capable
checkpoint; no loader or model-architecture defect was established.

This continuation changes only score retention. A zero decoder cutoff requests
the complete allowlisted score vector; the [processor][classification-processor]
does not encode that cutoff in the schema tokens. Runtime projection rejects
missing, duplicated, unknown or invalid scores. The existing adapter retains
`label_scores` and still applies 0.8 to derive `suggested_labels`. Expected
annotations, model assets, runtime lock, entity threshold, source-text limits
and no-write authority are unchanged.

Regression cases cover complete scores including 0.0, 0.79, 0.8 and 1.0;
incomplete output; unchanged advisory thresholding; malformed scores; and
source-free projection. These are software controls, not new quality evidence.
The exact combined candidate still requires native-hook replay, hosted checks,
a fresh model comparison and receiving verification. Inspect its full scores
before choosing a further diagnostic intervention. Do not fit thresholds on
this exposed development set and describe the result as held-out validation.

[completed-comparison]: https://github.com/edithatogo/rare-venomics/actions/runs/50251385895/job/154987347044
[classification-decoder]: https://github.com/fastino-ai/GLiNER2/blob/ed9963f2463609634e42116ba2b137d2bbfede04/gliner2/inference/runtime.py
[classification-processor]: https://github.com/fastino-ai/GLiNER2/blob/ed9963f2463609634e42116ba2b137d2bbfede04/gliner2/processor.py
