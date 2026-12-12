# V01 sweating documentation: reviewer instructions

Version 1, prepared 13 December 2026. This is a proposed reference-creation
protocol for issue #30. The clinical lead must settle the nomination rule and
training examples before the first independent review. Preserve the approved
instructions bytes and their SHA-256; do not revise them after seeing evaluation
performance. This document supplies no completed annotation or clinical
admission.

## Question and unit

For expanded eAtlas source records classified as stings, with a literally blank
structured `SWEATING` field, what explicit sweating documentation is available
in the two retained comment fields? The later extraction comparison will ask
whether deterministic rules recover that documentation accurately, with
acceptable observed review effort. This concerns what the source documents;
source-reported stings are not automatically confirmed Irukandji cases.

The provider defines `SWEATING` as whether the patient experienced sweating.
The exact definition and the two comment-field definitions are in the received
[expanded metadata](../venomics-curation-2026-12-11/v01/expanded-accompanying-metadata.txt).
The [source-presence protocol](../v01-issue30-2026-12-12/protocol.json) binds the
actual source versions, headers, encodings and source-record keys.

Each document is one unchanged `EVENT_COMMENTS` or `PATIENT_COMMENTS` string.
Both fields are retained when nonblank. Review every presented document,
including those containing no sweating wording. No keyword search determines
eligibility. A source record, a document, a report, a person and a clinical event
are different units. Neither a source key nor an opaque document identifier
establishes a unique person or event.

## Independent first passes

Two people with relevant task expertise complete separate first passes. Record
each person's private identifier, reviewer identifier, relevant expertise,
completion time and independence declaration. The clinical lead assesses
qualification and training. The software checks declarations and consistency;
it cannot establish that the people are qualified or that they worked
independently. A third person is not mechanically required for adjudication.

Each reviewer receives only their own blank form and these instructions, with
the exact source-field text. Do not supply extractor output, candidate rules,
proposed reference labels or the other reviewer's answers. Keep source linkage
assessment separate. Do not consult the other first pass until both have been
completed and preserved with whole-file hashes.

Record actual active review time in seconds for each unit. Do not enter an
estimated duration, a planned duration or zero for an unreviewed unit. Zero is
accepted by the format only when it is the actual recorded observation; the
clinical lead must assess the measurement process. Preserve interrupted and
unfinished reviews. The stored completion time is a declaration, not a
verified observation of when the work occurred.

## Label states

Every selected document must have one status. Do not delete difficult units.

| Status | Use | Evidence object |
| --- | --- | --- |
| `pending` | Review has not finished; blocks intake | `null` |
| `evidence` | Representable nominated statement | Exact span/attributes |
| `no_nominated_fact` | No eligible statement found | `null` |
| `ambiguous` | Unresolved interpretation or conflict | `null`, with reason |
| `excluded` | Protocol exclusion | `null`, with reason |

`no_nominated_fact` means no eligible statement was documented. It does not
mean the person did not sweat. An explicit statement denying sweating is an
`evidence` label with assertion `absent`. An uncertain statement in the source
can be `evidence` with assertion `uncertain`; uncertainty in the reviewer is
instead `ambiguous`.

The current evaluator supports one nominated fact per document and field.
If a document contains incompatible assertions, subjects or temporal relations,
use `ambiguous` and explain the conflict. Do not silently choose one or turn the
conflict into `no_nominated_fact`. Hypothetical, conditional or future meanings
that cannot be represented faithfully remain ambiguous or are excluded by an
agreed rule, with the coverage loss recorded.

## Exact span and attributes

The proposed nomination rule is the shortest continuous expression needed to
represent the sweating assertion, including attached negation or uncertainty.
Reviewers must agree span-boundary examples during training. If multiple
expressions have the same assertion, temporal relation and subject, nominate
the earliest qualifying expression. Context may determine the attributes;
do not invent a statement that is absent from the source.

An evidence object has exactly these fields:

```json
{
  "start": 0,
  "end": 8,
  "literal": "sweating",
  "assertion": "present",
  "time": "current",
  "subject": "patient"
}
```

This is an invented format example. It is valid only for a document whose exact
first eight characters are `sweating`; it is not a label for a real record.

- `start` is inclusive and `end` exclusive, using Python Unicode code points.
  They are integers, not booleans, byte offsets or JavaScript UTF-16 offsets.
- `literal` must equal the unchanged document substring at those offsets.
  Preserve whitespace, accents, punctuation and embedded line endings. Do not
  concatenate fields, normalise Unicode or trim the document before labelling.
- `assertion` is `present`, `absent` or `uncertain` as stated in the source.
- `time` is `current`, `historical` or `unknown`. Current refers to the reported
  index sting episode, not the calendar date of the review. Do not guess when
  context does not establish the relation.
- `subject` is `patient`, `other` or `unknown`. Do not assign another person's
  symptom to the index patient. Use unknown when the source leaves this unclear.

Valid offsets prove a literal match; they do not prove that the chosen span
semantically supports the attributes. Qualified review remains necessary.

## Linkage and locked partitions

A qualified source reviewer completes the private mapping ledger. Retain a
record's actual source key in the private index and provide report, event and
person identifiers only where the evidence supports them. Leave unknown
identities null. Record the evidence and uncertainty in the reason fields.
Do not identify people by searching public narratives or infer identity from
similar dates, locations or symptoms alone.

The admissible grouping bases are a reviewed event, a reviewed report, or a
conservative possible-overlap group. Such a group is a
dependence boundary for development/evaluation separation. It need not be a
claim that all its records describe the same event. A shared article can report
several events. A report-level group may deliberately keep those events together
to prevent source leakage.

Both comment fields from one source record stay in one group. Known shared
report, event or person identifiers must not cross groups. A group must remain
entirely in development or evaluation. Document why potential overlap outside
the group is acceptably resolved or conservatively contained. Unknown groups
must not become invented independent singletons. If a usable separation cannot
be defended, retain the hold or a reasoned exclusion; do not claim independent
evaluation. Conservative groups do not establish biological independence.

Lock the group and partition ledger before developing extraction rules or
viewing evaluation outcomes. If source strata such as hospital, lifesaving or
media are used, separately justify their labels; `HOSPITAL`, `PATROL` and
`RETRIEVAL` alone do not establish reporting origin or first contact. Source
origin, first care contact and subsequent transport/ED care are separate facts.

## Adjudication and return

Preserve both first-pass files unchanged. The adjudication file binds their
whole-file SHA-256 values and the locked mapping SHA-256. Account for every
document, record the adjudicator and actual effort, and explain each final
decision. Retain disagreements in the original files even when resolved.
Pending or ambiguous final decisions block reference export. An exclusion must
agree between the mapping and final annotation ledgers and retain its reason.

Only final `evidence` and `no_nominated_fact` labels become reference entries.
Excluded units remain in the private audit trail and denominator accounting;
they never become null reference facts. Development labels remain separate from
evaluation gold labels. Do not use evaluation text or labels to tune rules.

## Privacy and interpretation

Work only in the existing approved local or specifically approved processing
environment. Opaque document IDs are pseudonyms; the text can still identify
people. Keep packets, reviewer identities, source maps, spans, reference labels
and evaluation outputs private. No patient-text processing occurs in public
GitHub Actions or Hub publication. An aggregate technical receipt still needs
appropriate disclosure review before public release.

The literal-blank stratum has no observed structured sweating fact. Its
structured observations therefore remain omitted, not manufactured as explicit
nulls. Report additional exact-supported non-null facts and additional false
assertions separately from missing predictions, explicit abstentions and
correct-empty outputs. The paired evaluator can count an emitted null as
correct where an omitted prediction is incorrect; that difference does not
represent recovered clinical information.

Prespecify the complete metric family, clinically justified error/workload
criteria and appropriate uncertainty method before evaluation. The existing
leave-one-group-out range is a descriptive sensitivity measure, not a confidence
interval. This instruction draft, software validity and synthetic tests do not
establish clinical accuracy, source truth, N1 admission or closure of issue #30.
