# T07 synthetic native receiving: retrospective evidence bundle

First bounded receiving use of the [central research experiment evidence
standard](https://github.com/edithatogo/repository-standards/blob/2806127b19b0f0d50a457586a553cf1b18c72351/docs/research-experiment-evidence-standard.md).
This is a technical replay of the retained synthetic native output, not a new
scientific experiment or a numerical qualification.

- [Run definition and attempt](run.json), [actual receipt](receipt.json),
  [result](result.json)
- [Parameters and explicit selected members](parameters.json), [observed
  environment](environment.json)
- [Stage graph](graph.json), [BPMN 2.0 source with geometry](pipeline.bpmn),
  [Mermaid process](pipeline.mmd), [generic evidence-lineage ER](lineage.mmd)
- Existing source receipt: [29 November native named
  qualification](../t07-native-named-receiving-2026-11-29.json); [original
  native
  run](https://github.com/edithatogo/rare-venomics/actions/runs/46244370477);
  [receiving PR #136](https://github.com/edithatogo/rare-venomics/pull/136).

Run definition binds the exact receiving source revision
`c86ddda6755d2441bd7bfe986a4b912f88e352b8`. The observed local operation was
`named_artifact_receiving.verify_named_artifacts(extracted, summary_pin)` in
CPython 3.13.5, after archive byte-count, SHA-256 and ZIP integrity checks and
allowlisted extraction into a temporary directory. All 26 payloads passed. The
synthetic bundle retains only small engineering metadata and the actual
aggregate verification result; it does not republish source tables. The original
CI artifact is ephemeral; its observed expiry is 13 December 2026. Durable
source preservation remains held. No HF upload, data admission, new fit or
clinical inference is authorised.

The central verifier/renderer and schema were reconstructed byte-for-byte at
`2806127b19b0f0d50a457586a553cf1b18c72351` and checked against the exact
upstream Git blobs `30895c12141120b407f42a925e98475a9b8499d8` and
`2ff1768199004e1eed3ec912cf796f32fe82ea83`. Actual central `verify` passed;
actual `render` into two separate empty directories produced byte-identical
diagrams. Local Python 3.13.5 and already available fastjsonschema 2.21.2 were
used; no consumer dependency or workflow is added. The diagrams describe the
observed successful path; failure at any gate is fail-closed. The generic ER is
lineage rather than a domain data model. No full visual or XSD certification.

Reproduce the envelope check and regenerate the diagrams from a trusted checkout
of the pinned central revision:

```sh
python "$STANDARDS/scripts/research_evidence.py" verify research/\
qualification/t07-synthetic-native-receiving-2026-12-07/run.json
python "$STANDARDS/scripts/research_evidence.py" render research/\
qualification/t07-synthetic-native-receiving-2026-12-07/graph.json \
  "$NEW_EMPTY_DIRECTORY"
```

Compare the generated files to the retained hashes. The complete local
environment lock is not established. The central verifier validates envelope
structure and definition identity, not authenticity of source bytes or
scientific validity. This bundle retains the original receipt separately and
does not supersede its limits.
