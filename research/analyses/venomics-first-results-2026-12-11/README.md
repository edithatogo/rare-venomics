# First bounded venomics results

This work package implements the first questions supported by the received
sources. It preserves independent V01 clinical, V02 animal and T06 host-response
streams, with one explicitly linked Bothrops pilot.

## Frozen questions

| Stream | Question | Unit or denominator |
| --- | --- | --- |
| V01 clinical | Early versus inpatient flags | 116 patients |
| V01 aggregate | Australian burden definitions | Hospitalisation margins |
| V02 animal | Venom profile variation | 14 culprit snakes |
| Joint V01/V02 | Venom groups and unclottable blood | The same 14 pairs |
| T06 response | Matched response sensitivity | Four donors |

Australian table margins overlap and do not constitute independent cohorts.
Patient and donor identities retain their source-reported evidence tier.

The exact protocols, prior knowledge, source rights, full analysis families,
methods, literature queries and provisional journal decisions are in
[V01](v01/README.md), [Bothrops](bothrops/README.md) and [T06](t06/README.md).
Those definitions are prospective to the new computations, although the
original publications and earlier structural qualification were already read.
These are reproducibility benchmarks using existing observations.

The Bothrops captive reference is excluded because its description conflicts
between a pool and a single animal. The recorded clinical endpoint is not
relabelled as adjudicated venom-induced consumption coagulopathy. T06 retains
unrecorded culture and batch allocation as limitations; no population inference
or genetic susceptibility claim follows from four donor contexts.

## Implementation and execution

The three consumers reuse existing source qualifiers, the bounded workbook
reader, exact rank helper and Python standard library. No additional analytical
dependency, source script, model service or scheduler is introduced. The
[fixed runner](../../../scripts/venomics_first_results.py) reuses the existing
public Hugging Face download client and read-only Strict CI validation helpers.
It receives exactly 20 registered original objects at the already accepted
immutable Hub revision. The AIHW projection is separately pinned in Git.

The new current-main workflow has read-only GitHub permissions and no Hub write
credential. It checks the frozen protocol against its historical Git revision,
verifies code and independent review hashes, executes only the three fixed
consumers, and retains five explicitly allowed aggregate result files plus
execution receipts. An input or execution failure remains visible while the
other independent consumers continue. Participant-labelled working tables are
outside that artifact boundary.

The trusted existing publisher receives eligible results only after their
independent interpretation and N2 review. The execution source and later
substantive results are two integration boundaries of the same work package:
trusted main is required before the real hosted execution can occur. Neither
integration is a claim that all future questions or sources are qualified.

## Review and receiving

Independent authors and reviewers challenge clinical timing and censoring,
exact tied-rank inference, complete comparison families, donor matching,
fractional measurement interpretation and execution boundaries. Reviews retain
findings, repairs, analytical oracles and invented-input falsification checks.
Source-design qualification is already received under PR212; Colab engineering
is separately received under PR213. The [ownership record](receiving-and-ownership.json)
reconciles these bounded packages and preserves unrelated active work.

The local full Strict baseline failed because required native tools and history
were unavailable. The attempted native-hook installation also failed because
the required privacy runtime and scanner paths were absent. These are retained
failures. The authorised API-staging route still requires the actual installed
hook on the exact current-base merge tree, full hosted checks, changed-blob
verification and successful receiving-main checks.

Scientific result interpretation, complete output tables and publication
readback are recorded after the actual hosted run. No real-data result is
claimed by this pre-execution source preparation.
