# V01.03c — verify actual local run inputs (candidate)

5 December 2026; base `82783853e2fa97c79efe06300aa17f5a523093ae`.
Refs [issue #30](https://github.com/edithatogo/rare-venomics/issues/30),
[received evaluator
preparation](../../conductor/archive/v01_model_eval_20261204/index.md),
[active V01 plan](../../conductor/tracks/v01-toxinology/plan.md) and
[local runner policy](../local-development.md).

## Scope and implementation

The received RunSpec binds declared SHA-256 identifiers but did not verify
the files behind them. Before selecting a real execution adapter, extend
the existing [run contract](../../scripts/clinical_extraction_run.py)
with a canonical nonempty manifest of relative POSIX file names, positive
integer byte lengths and SHA-256 digests. The existing
[exact artifact verifier](../../scripts/model_eval.py) is reused; no
new dependency, runtime, downloading or generic inference service.

`asset_manifest_digest` binds the canonical JSON object with schema
clinical-extraction-assets-v1 and files mapping (values are size/hash
pairs) to RunSpec.assets_sha256. `verify_run_inputs` checks this identity,
enumerates the dedicated materialized local snapshot, rejects missing or
extra files, linked entries and mismatched sizes/digests, and checks
actual prompt, runtime lock and generation settings against their
declared hashes. The operator supplies a stable, dedicated snapshot,
not a shared symlinked model cache or a directory with concurrent
writers. No model file is deserialized or executed. Hash validation is
not a sandbox, proof of provider origin, applicable terms, complete
provider-required roles, software safety or protection against
concurrent replacement. Independently verify the model revision and
review the complete required file inventory before constructing pins;
recheck immediately before actual loading. The code revision,
benchmark admission and runtime/device facts remain separately gated.
The existing output identity and exact evidence scorer are unchanged.

## Actual focused validation

Reconstructed existing source and tests in an isolated development
directory; verified original Git blob identities:
clinical_extraction_run.py 30ea52389418dc46febf086cb49af72ce21dc741,
clinical_extraction_eval.py acd60609c28ae62deb63bd46f848df689913f873,
model_eval.py f660c653455f68bfc2e6ee4e68145be0df24b666,
test_clinical_extraction_run.py 35a296dda45ffea49df0f30eff929c6d3bd2a08a.
Initial test discovery failed on the missing new functions. Then five
new tests passed; combined existing three and new five passed without
PYTHONPATH. Python 3.13.5, coverage.py 7.13.3 measured 102/102 statements
and 50/50 branch outcomes in clinical_extraction_run.py; changed
statements 35/35 and changed branch outcomes 24/24. Command:
`env -u PYTHONPATH python -m coverage run --branch
--include='*/clinical_extraction_run.py' -m unittest discover -s scripts/tests
-p 'test_clinical_extraction_*.py' -v`
in the isolated checkout containing the two run-contract test modules.
Exact tested candidate blobs dd1d3107d114fb06e5c081e1f94e2d8c41cd79fd and
036e10fac441ae7331ceb68ddf2e41bd87e6959a. Synthetic placeholder bytes
only, no model or clinical data. Negative fixtures cover empty/mismatched
manifest, invalid pins, traversal-shaped inventory keys, missing,
extra, tampered, wrong-sized and linked files, and changes to each
non-model run input. Local Ruff and pinned full Rust/Python toolchain
were unavailable; the actual current-base hosted full native-hook,
strict, privacy, dependency and provider checks and independent review
are required. No actual-device acceptance.

## Handoff

This is the next bounded V01.03c technical preparation candidate.
The active V01 plan is owned by concurrent PR #94, so do not modify
or overwrite that path; reconcile the link after its receiving gates.
V01.model_reference remains conditional. Actual provider access/terms,
original checkpoint reconciliation, approved device and independent
clinical benchmark/N0/N1 admission are not established. Do not execute
a real clinical benchmark or advance model generations before those
gates. No scientific milestone closed or graph change.

## 5 December — actual hosted failure and direct manifest validation

The original #95 hosted receipt, artifact 15908192246 from run
[47463064755](https://github.com/edithatogo/rare-venomics/actions/runs/47463064755),
187527 bytes, SHA-256
`e4cc853f35bc3e744a27b64592f4eae512c77791ae2e78b1b4f0b5fb3b7601a1`,
50 unique CRC-valid entries, passed 33/34 strict checks, 180 harness
tests and 35/35 patch lines. Only `python-format` failed for
test_clinical_extraction_assets.py. No successful native-hook receipt
or Codecov upload followed; preserve this failure.

[Review
comment](https://github.com/edithatogo/rare-venomics/pull/95#discussion_r4808236353)
identified that a malformed manifest could receive a digest before
subsequent inventory verification rejected it. No traversal was
performed; nevertheless the digest boundary must reject malformed keys.
The successor validates canonical relative slash-separated paths
before hashing, rejecting empty/dot/dot-dot components, absolute and
noncanonical separators, backslashes, colons and ASCII control
characters. This is an explicit portable path subset for checkpoint
assets, not a complete filesystem sandbox. Actual inventory equality
and byte checks remain unchanged; stable materialized directory
assumption and admission limitations retained.

Actual development-container red/green at verified original blobs:
12 negative subtests failed before the production change; afterward
all eight run-contract tests passed (Python 3.13.5, no PYTHONPATH).
Coverage.py 7.13.3: 104/104 statements and 52/52 branch outcomes in the
complete run module. Candidate tested Git blobs
`560083b44b9801929a5ab4907324adca3c177947` and
`53f36f4090bfc90b35360b2c450ad789acb34cb3`.
The test comprehension was reformatted to address the reported Ruff
failure; pinned Ruff unavailable locally, require actual hosted format
and full gates again. No real checkpoint, model runtime, data or
scientific acceptance. No change to concurrent #94 V01 plan ownership.
