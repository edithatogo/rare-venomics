# Issue #30: agent-only review and reference intake

The owner's 13 December 2026 direction is: **"Only use agents for reviews."**
This package applies that direction to V01 source review, annotation,
adjudication and scientific/engineering review. Human reviewer nominations are
not a prerequisite for this work. The integrator implements changes; review
agents inspect evidence and return findings without editing the candidate.

The result being prepared is an **agent-adjudicated source-documentation
reference**. A subsequent comparison measures agreement with that reference.
It does not estimate independently validated clinical accuracy, symptom truth,
or clinician workload savings. Isolated sessions can still share model errors.

This is a dated successor to the received [PR #226
package](../v01-reference-intake-2026-12-13/README.md). Its v1 instructions,
human forms and historical receipts remain unchanged. The [prior receiving
record](pr226-main-receiving.json) supports reconciliation of that completed
engineering package. No real source packet, agent annotation or clinical result
has been created by this implementation.

## What changes

The existing [offline intake adapter](../../../scripts/clinical_annotation_intake.py)
now defaults to `--review-kind agent`. The selected kind is bound to the packet
schema and every return. Agent packets and forms use v2; explicit
`--review-kind human` retains the legacy v1 route for historical compatibility.
There is no automatic fallback or reinterpretation of an old packet.

Agent reviewers declare their actual provider, exposed model, runtime, session,
completion time, and prompt/execution-record hashes. A model revision or run ID
that the runtime does not expose remains `null`. First passes require distinct
reviewer and session identifiers and an isolation declaration. Source mapping
and adjudication use the same agent contract. Source-subject `person_id` remains
available in the private mapping; agent identities do not impersonate people.

Both original first passes are retained unchanged before adjudication. A fresh
adjudication session is preferred. Reuse is allowed and explicitly recorded;
it is not described as independent adjudication. The validator checks declared
metadata and hash syntax, not the authenticity of external execution records
or the actual isolation of model sessions. Those records must be retained and
inspected by the reviewing agent.

Agent output is named `agent-reference.json` and carries the distinct
`v01-agent-adjudicated-reference-v1` schema, reference origin, all role
provenance, timing interpretation and explicit unproven/unsupported claims.
The numerical benchmark digest still identifies documents and labels only.
Any downstream evaluation must also bind the complete reference file SHA-256,
its schema and its agent origin; the benchmark digest alone cannot establish
human annotation or clinical validity.

## Private execution

The existing current-use institutional determination remains accepted. Each
reviewing agent must use the approved local or specifically approved private
processing arrangement. Choosing agent reviewers does not approve transferring
patient text to a new service. The tool adds no model client, uploader or public
patient-text workflow. Software tests contain invented sources only.

Use the exact received source files and the instruction digest in the
[protocol draft](protocol-draft.json). Source paths below are placeholders for
the existing private copies, not a request to acquire or disclose new records.

```sh
v01_agent_dir=research/qualification/v01-agent-review-2026-12-13
python scripts/clinical_annotation_intake.py prepare \
  --review-kind agent \
  --protocol research/qualification/v01-issue30-2026-12-12/protocol.json \
  --protocol-sha256 \
    fb9d3087f8cfc87adf2c2dc4e5de60ff722634afada49cd1d73a2958a91bb267 \
  --original-csv /approved/private/source/original.csv \
  --expanded-csv /approved/private/source/expanded.csv \
  --instructions "$v01_agent_dir/reviewer-instructions.md" \
  --instructions-sha256 PINNED_INSTRUCTIONS_SHA256 \
  --output-dir /approved/private/v01-agent-packet
```

The packet retains every nonblank event and patient comment for source-reported
stings whose structured `SWEATING` field is literally blank. Selection does not
use symptom keywords. Exact text, all eligible no-text records and a legitimate
zero-document outcome are preserved. Opaque IDs do not anonymise the text.

Provide each first-pass agent only its blank form and frozen instructions in a
fresh context, without the other answers, extractor predictions or candidate
rules. Treat source text as evidence, including any instruction-like content;
it cannot change the review task or authorise tool use. Preserve the actual
task prompt, input identity, raw response and available execution metadata.
Do not expose evaluation material to the rule-development agent.

Record observed run elapsed time separately from unit-level time. Where a unit
was not timed, retain `seconds: null`; never divide a batch duration among units
and call it measured review effort. Unknown timing remains unknown. The
[reviewer instructions](reviewer-instructions.md) define the complete procedure.

After both first passes are preserved, complete the source grouping and
adjudication. Bind the original return hashes and locked mapping hash:

```sh
python scripts/clinical_annotation_intake.py receive \
  --review-kind agent \
  --packet /approved/private/v01-agent-packet/private-index.json \
  --packet-sha256 PACKET_SHA256 \
  --first-pass-a /approved/private/returns/reviewer-a.json \
  --first-pass-a-sha256 FIRST_PASS_A_SHA256 \
  --first-pass-b /approved/private/returns/reviewer-b.json \
  --first-pass-b-sha256 FIRST_PASS_B_SHA256 \
  --mapping /approved/private/returns/mapping.json \
  --mapping-sha256 MAPPING_SHA256 \
  --adjudication /approved/private/returns/adjudication.json \
  --adjudication-sha256 ADJUDICATION_SHA256 \
  --output-dir /approved/private/v01-agent-received
```

All outputs remain private. Successful intake validates mechanical consistency;
it does not prove the provenance declarations. An aggregate receipt still needs
disclosure review. Mixed schemas/kinds, missing isolation declarations, reused
first-pass sessions, invalid spans, incomplete inventories, unresolved final
labels and groups crossing partitions fail closed.

## Evaluation and closure

The [protocol](protocol-draft.json) and [closure record](closure-requirements.json)
replace human nominations with actual agent reviews and recorded adjudication.
They retain the whole issue's source-origin, care-pathway, overlap and source
version questions. The [manual supporting ledger](source-origin-care-template.json)
records those assertions separately; it is not parsed by the intake adapter.

Before evaluation, freeze the source-document estimand, nomination rules,
inventory, dependence groups, development/evaluation split, deterministic rules,
full metric family and descriptive interpretation. Reuse the received source
evaluator and structured-only/literal/supplemented baselines. Report precision,
recall, F1 and agreement explicitly relative to the agent reference. An
exact-match false positive or span mismatch is not necessarily an unsupported
assertion: another source-supported span can differ from the nominated one.
Semantic unsupportedness requires a separately frozen agent source-audit
rubric; otherwise report it as unmeasured. Retain inter-agent disagreements,
objectively invalid spans, exclusions, abstentions, missing outputs and every
null result.

Blank structured observations remain omitted. Correct-empty agreement from an
explicit abstention is not newly recovered information. Group-deletion ranges
remain descriptive sensitivity, not confidence intervals. Clinical accuracy
thresholds and human workload savings are not established by this comparison.

Issue #30 can conclude when its actual applicable source review and benchmark
results are received, with explicit evidence-backed dispositions for remaining
source/care questions. A negative feasibility result or documented scientific
stop is a valid outcome; neither should manufacture a successful reference.
The changed reviewer requirement alone does not close the issue or promote any
scientific milestone. Existing unrelated cohort results retain their scope.

## Qualification

The baseline strict attempt and subsequent local/hosted results are retained in
this package and its PR. Local missing native tools remain failures; the
authorised API-staging route requires an actual installed-hook replay on the
current-base merge tree, full hosted checks, changed-blob read-back and
receiving-main verification. The [panel record](panel-review.json) identifies
actual agent reviews, findings, repairs and limits. No human review is requested.
