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
temporary inputs and are absent from artifacts and console diagnostics.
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
text. IDs, title digests and timestamps bind each case. Later provider edits
fail evaluation and require explicit reference review. A supplied snapshot
does not independently prove current provider freshness. No raw title corpus
is committed. Span quality has no adjudicated reference in this pilot.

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
