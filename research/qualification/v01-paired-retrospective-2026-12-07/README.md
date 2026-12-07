# V01 paired evaluator: persisted retrospective software acceptance

This bundle records a new, reproducible software acceptance attempt on 7 December
2026. The unchanged evaluator and its original six tests passed, and an independent
finite oracle matched all 12,288 invented cases. It provides bounded assurance of
the retained code. Scientific acceptance, benchmark admission, N1 freeze and
publication remain unperformed.

## Historical boundary and source lineage

The final combined PR #113 head was
`b3e6f0d7970f5d46f37f378ad3e9485ddf1f72a1`; its receiving main commit was
`de4ba1d1b104d223f503ebe4d650d081e81f4cf1`. The three files below are byte-identical
at both revisions and at retained main
`11ce72351bfba6db344231129c95a7a182cfd4cc`, the source revision for this attempt.

| Retained source | Git blob | SHA-256 |
| --- | --- | --- |
| `scripts/clinical_extraction_eval.py` | `792310ada38f039abe10dfcca004b770b17aa12c` | `2218e80b783b9453f16e727be7514464b39490c4bb0dac7b37f81221d2a470bb` |
| `scripts/tests/test_clinical_extraction_eval.py` | `233a558cf13e6c2086a1e8430d4f80c3df8f34df` | `487095a161bbd2f3992136d1c986760dc09b9f8b5f986b9f9ec89d6697b10c5e` |
| `scripts/tests/test_clinical_extraction_paired.py` | `4f9aad184046660b102696d71212a6f291e61d7a` | `f50d2e785fde8934dee6707433cb6028838093c8b76e459ad4b9cd34086f6052` |

The earlier [retrospective review comment](https://github.com/edithatogo/rare-venomics/pull/113#issuecomment-7481985936)
reported six passing tests and an in-memory 12,288-case oracle. Its oracle driver
and standalone machine result were not retained. This bundle is a newly observed
attempt, not a reconstruction of that missing execution record. The earlier
[PR #113 review](https://github.com/edithatogo/rare-venomics/pull/113#issuecomment-7449510257)
and [PR #114 review](https://github.com/edithatogo/rare-venomics/pull/114#issuecomment-7449639606)
identify earlier heads. Exact-final-consolidation premerge independent review
remains **not verified**. The successful historical
[receiving Strict run](https://github.com/edithatogo/rare-venomics/actions/runs/47813513728)
is separate evidence and does not supply that missing review chronology.

The new driver at `scripts/tests/test_clinical_extraction_paired_oracle.py` is
separately bound by its SHA-256 in `receipt.json`. Its exact executed bytes are
archived once as `protocol/paired-oracle.py`, the retained protocol reference in
`run.json`. This is an archival source copy, not a second maintained
implementation. Neither new file is claimed to have existed at the historical
or retained-source revisions. Historical inputs use immutable external GitHub
references at the retained source revision; their recorded hashes do not freeze
the mutable working-tree evaluator or tests. New artifact revision labels
identify this content-bound evidence version. The run identity hashes the
canonical definition, following the existing central contract.

## What actually ran

`receipt.json` and `stdout.log` retain the observed execution of all six original
tests and the independent oracle. The driver verifies each of the three exact Git blob
identities before compiling that file, then runs the unchanged tests.
The source binding is to those files, not a complete local checkout. The observed
runtime was CPython 3.12.16 on Linux x86-64; the replay itself uses only the Python
standard library. This is focused local acceptance. It is not the pinned Python
3.15.2 full native hook, receiving-main qualification, or official owner-device
acceptance.

The independent oracle generates every combination of four prediction states
for each of two methods across three units: `4 ** 6 = 4096` combinations. It repeats
these for the three explicitly recorded group assignments, yielding 12,288 cases.
References contain two invented positive facts and one explicit null. Prediction
states are missing, explicit null, correct fact and wrong-subject fact. Expected
correctness is computed directly from retained reference keys; each group is
physically excluded and the two correct totals are recomputed on the remaining
units. It compares the agreement difference, whole-group deletion range, and
each of the four paired correctness category counts. It does not call the
production paired aggregation to derive expectations.

The two new normally discovered tests run the oracle and verify that it rejects
deliberately changed agreement, range and category outputs. Their observed
passing log and invocation are retained in `oracle-tests.log` and
`oracle-tests-receipt.json`. They do not write acceptance artifacts when discovered
by the ordinary test suite.

`repeat-receipt.json` records a second independent invocation of the same final
driver. Its `result.json` was byte-identical to the retained primary result.
`validation.json` records that comparison, refusal to overwrite an existing
attempt, and rejection of an evaluator whose bytes were deliberately altered.
The latter expected failure's actual receipt and log remain under
`negative-control/`; it produced no result. These software checks are separate
from the historical review and from scientific acceptance.

## Human interpretation of the machine result

The deterministic `result.json` has SHA-256
`1ba8e2b2f3f19fd7c36d06e875f1892760862cd0e08f29b1d131c97a24c847a4`.
Timing and environment details are kept in separate receipts. The oracle reports
12,288 checked cases and zero mismatches. Its canonical aggregate digest permits
byte-stable replay comparison; individual case outputs are regenerated by the
retained driver rather than stored as a large output file.

| Invented existing fixture | Observed result | Meaning within this software check |
| --- | --- | --- |
| Disposition: five units in three groups | Both correct 1; baseline only 1; candidate only 2; neither 1 | The four categories account for every declared unit. Missing predictions remain in the denominator. |
| Disposition: exact agreement | Difference `0.2`; whole-group deletion range `[0.0, 0.5]` | There is one net additional exact match among five invented units. Group deletion changes which invented units remain. This range is a sensitivity diagnostic, not a confidence interval. |
| Disposition: positive-fact F1 | Both methods `0.5714285714285714` | Exact agreement and positive-fact F1 measure different properties; correctly predicted nulls can affect agreement without changing this F1. |
| Transport: one unit in one group | Difference `1.0`; deletion range `null`; F1 `null` | Removing the only group leaves no units. The unavailable range remains null; no numeric uncertainty estimate is manufactured. |

`interpretation.json` supplies the same bounded decision for machine consumers.
Each claim identifies an output role and exact output digest, with JSON Pointers
and expected literal values. It does not silently promote a successful software
execution into a scientific decision.

## Replay and evidence checks

To reproduce this historical attempt, obtain a checkout retaining the three
exact input files at `11ce72351bfba6db344231129c95a7a182cfd4cc`. Run the archived
protocol copy with that source root and a fresh output directory outside tracked
evidence:

```sh
python research/qualification/v01-paired-retrospective-2026-12-07/protocol/paired-oracle.py \
  --source-root /path/to/pinned-source-checkout \
  --output /tmp/v01-paired-replay-unique-attempt
```

`--source-root` may also point to a tree containing only those exact three files,
as in this observed attempt. The driver refuses different source bytes or an
existing output directory.
Compare the new `result.json` digest with the value above. New receipt times,
absolute command paths and observed environment are expected to differ. Keep a
failed attempt's outputs and use a new output path for another invocation.

The actual original attempt command remains verbatim in `receipt.json`; it used
the working-tree driver before its identical bytes were archived. Ordinary
discovery continues to test the current evaluator through the maintained test
module, without enforcing the historical source hashes:

```sh
python -m unittest discover -s scripts/tests \
  -p 'test_clinical_extraction_paired_oracle.py' -v
```

The bundle reuses `repository-standards` revision
`2806127b19b0f0d50a457586a553cf1b18c72351`, its existing
`scripts/research_evidence.py`, and its run-envelope schema. With that exact
central checkout and its `fastjsonschema==2.21.2` dependency:

```sh
python /path/to/repository-standards/scripts/research_evidence.py verify \
  research/qualification/v01-paired-retrospective-2026-12-07/run.json
mkdir /tmp/v01-paired-diagrams-unique-attempt
python /path/to/repository-standards/scripts/research_evidence.py render \
  research/qualification/v01-paired-retrospective-2026-12-07/graph.json \
  /tmp/v01-paired-diagrams-unique-attempt
```

The central verifier checks the envelope and canonical definition identity;
artifact bytes, claim bindings and output meaning require the accompanying
integrity check and review. `pipeline.bpmn`, `pipeline.mmd` and `lineage.mmd` are
canonical descriptive outputs of that central renderer. The BPMN is
non-executable, and the generic ER diagram describes evidence lineage rather
than clinical data. No separate renderer/schema is introduced here.

## Decision and limits

Engineering acceptance is bounded to this unchanged paired scorer and the
specified invented cases. The three group assignments are finite selected
shapes, not an exhaustive proof over arbitrary input sizes or all possible group
assignments. Original validation tests remain useful but the oracle is not an
independent validation of all parsing behavior. The fixture differences do not
estimate clinical performance, model improvement, error rates, benefit, workload
or population uncertainty. No patient data, corpus content, ontology, clinical
annotation or model prediction was acquired or executed for this attempt.

Scientific status remains `not_assessed`, publication remains `not_published`,
and `n1_frozen` remains false. Source rights, clinical annotation, licensed real
sources, prospective protocol, scientific power, evaluation cohort and
owner-device gates remain with their existing owning plans. The small driver,
invented fixtures, summaries and receipts are retained in Git. They do not admit
a new dataset or require large-artifact transfer. This record does not change
the original premerge evidence gap or claim the full repository integration gate.
