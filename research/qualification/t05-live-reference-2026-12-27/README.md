# T05 public reference check

The first manual refresh after [PR #503](https://github.com/edithatogo/rare-venomics/pull/503)
failed in [run 52066925227](https://github.com/edithatogo/rare-venomics/actions/runs/52066925227).
The 43 offline tests passed. The live step returned a runtime error and
produced no files. Its response bytes are unavailable.

## Diagnosis

The [diagnostic receipt](qualification.json) compares two parsers on the
same response from the public Reactome search service. The old parser
rejected it. The repaired parser resolved the fixed human reference
[R-HSA-4839726](https://reactome.org/content/detail/R-HSA-4839726).
This demonstrates one reproducible failure. It cannot establish the
exact response from the earlier job.

The provider used the more specific class `TopLevelPathway`. The
[receiver](../../../scripts/t05_multiomics_reconcile.py) requires both
stable identifiers, explicit Pathway group and parent type, the single
human species and the reviewed name for this class. Generic Pathway
fixtures remain covered. Duplicates and conflicts still fail.
CLI diagnostics identify the service and bounded HTTP response code.
They omit URLs, response bodies and exception messages.

## Verification and limits

The [review](review.json) covers the isolated implementation. Its first
run passed 45 tests with nine of 12 changed lines covered. An additional
test checks an unknown host and an out-of-range status. All 46 tests
then passed with 12 of 12 changed lines covered. Reproduce them with

```sh
python3 -m unittest scripts/tests/test_t05_multiomics_reconcile.py \
  scripts/tests/test_t05_v01_v02_qualification_runner.py \
  scripts/tests/test_qualification_manifest.py
```

After protected receiving, run the existing
[public metadata profile](../hosted-qualification-receiving-2026-12-27/README.md)
again. Check the four output files, ten requests and exact reference
identities against the receiving revision. Retain all failed attempts.
An ontology reference or incomplete coverage of BioSample identifiers
cannot establish biological pairing or independence. Both analysis
and sample-wise correlation stay closed.
