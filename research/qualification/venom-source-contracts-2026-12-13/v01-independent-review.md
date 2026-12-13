# Independent V01 mapping v3 final candidate review

Reviewer: `/root/next_v01_review`. Scope: source-mapping preservation and
downstream contract compatibility. This is engineering acceptance, not new
clinical reference or scientific-result acceptance.

## Decision

**Accepted within the reviewed scope.** The initial malformed-schema
error-handling finding is repaired. No remaining blocking finding was
identified in the bounded code, invented-fixture and
actual-association-metadata review.

Exact reviewed source SHA256s:

- `scripts/clinical_annotation_intake.py`:
  `b5538c3c088720c25e734f837baef83d63970958eb19012ca76332ff7be57eff`
- `scripts/v01_agent_reference_eval.py`:
  `8b32915fe9f5aa0230392cc04de2c16611f5ccff0204bccc36b65f5c7e07a451`

All candidate source and test identities are recorded in
`candidate-source-identities.json`. Copies were made into a reviewer-only
snapshot and checked against the live candidate before execution.

## Independent checks

The invented seven-unit graph traversed report A, an event identity, a person
identity, possible report B and a source key through four excluded bridge
documents. It rejected admitted endpoints in different groups or partitions,
including 24 shuffled unit orders. The valid control passed. Equal opaque
values in different identity namespaces remained distinct.

Malformed association objects and types, missing basis on excluded units,
blank possible-report uncertainty on excluded units, malformed excluded event
identity, incorrect packet binding, missing reviewer execution provenance,
empty reviewer session and nonfinite timing all failed closed. The v3
supplied/possible distinction was retained.

An invented v3 reference was received and evaluated successfully. Changed
preserved mapping bytes failed the byte checksum. Updating the outer mapping
pin alone still failed the original adjudication binding. No actual clinical
evaluation was run.

The repaired preserved-schema guard now rejects a list schema with
`ValueError`; the CLI returns code 1 with its generic failure receipt and no
stderr. The root's added list/object schema CLI regression also passed. The
original candidate finding and its failed execution remain preserved
separately under `candidate-review-1`.

Copied existing suites independently passed: **36 intake tests and 13
evaluator tests**. Full commands and exit codes are in `existing-tests.json`;
logs are saved alongside it.

## Actual additive serialization review

Reviewed output: private `mapping-v3.private.json`, SHA256
`7ea6816a46f69826ee44d5631f8e5859896f279d35c929f9eebbd4ee3e780d16`, 1,449,190
bytes.

Every association set was compared with the previously hash-pinned rich
mapping and source-citation registry. The complete inventory is 861 documents
and 840 supplied associations: 839 `cited_document` associations and one
`supplied_message` association. Seven documents have two associations and two
have three; these nine multi-report documents retain all 20 associations.
There are 820 single-association documents and 32
unresolved/no-associated-report documents.

All nonreport unit fields, top-level provenance, original uncertainty,
evaluation assignments and the one conservative dependence group remain
unchanged. Every event/person ID remains null. All source report/message
identities remain externally unresolved. No candidate association was added or
promoted. The original reviewer declaration is retained as the provenance of
existing decisions, not a declaration that a new review occurred.

All 184 current historical private files match the producer's preserved
before/after manifest. The independently observed prior source hashes for the
rich mapping, legacy intake mapping and relationship ledger remain unchanged.
This reviewer did not independently observe all 184 files before
serialization; the corresponding limitation is explicit in the receipt.

The original serialization receipt remains intact. Its earlier evaluator
source hash records the state when the serialization validation ran; no
evaluator was run on the actual data. The independent final receipt binds the
repaired evaluator source separately. Historical adjudication was not rebound,
and no clinical reference, label, extraction result or scientific claim was
regenerated.

## Exact independent commands

```text
python /mnt/data/rare-venomics-continuation-review-20261213/v01/candidate-review-2/adversarial_probe.py
python /mnt/data/rare-venomics-continuation-review-20261213/v01/candidate-review-2/verify_actual_projection.py
```

Existing suite commands are recorded verbatim in `existing-tests.json`.
Aggregate actual-data validation is in `actual-projection-review.json`; all
private row identifiers and narratives are excluded from that receipt.

No production/source files or remote state were modified by this reviewer. No
actual narratives or labels were inspected, no clinical benchmark was run, and
no author was contacted.
