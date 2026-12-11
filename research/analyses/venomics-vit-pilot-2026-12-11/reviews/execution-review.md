# Independent VIT execution-boundary review

**Decision: accepted before execution for the runner/workflow engineering scope.** The scientific consumer, the forthcoming publisher URL extension, final source manifest and final freeze remain separately reviewed gates. This agent authored none of the reviewed code and ran no biological effects.

## Finding repaired

The original gate CLI persisted its receipt only on success. That meant a gate rejection could lose its structured failure record. The repaired code initialises a failed receipt, writes it in finally and returns a nonzero exit. It retains only a valid immutable source revision and the exception type. An invalid revision is recorded as null. Both the author regression and independent synthetic adversarial checks confirm that raw exception text is absent and that the consumer is not started.

## Checks actually completed

- All nine runner tests pass under the locked Python 3.15.2 environment.
- Four independent synthetic checks pass: controlled failure receipts for valid and invalid revisions, output-symlink rejection and controlled source-receive failure without a consumer call.
- The pinned actionlint executable accepts the workflow with no findings.
- Complete runner, tests, workflow and unchanged path/gate dependencies were inspected. Their exact sizes and SHA256 hashes are bound in execution-review.json.

## Accepted boundary

The wrapper fixes the consumer command and the three GSE92866 input basenames. It checks historical/current protocol equality, all required code/review hashes, the original source manifest and immutable Hub revision. Every received object is checked by full length and SHA256. A freeze cannot supply a different command or additional input family.

The workflow requires exact repository identity, main ref, source SHA and workflow identity. It uses the existing bounded Strict CI gate and rechecks current source. Its gate receipt explicitly does not confer scientific admission. Contents/actions permissions remain read-only; the gate alone receives its read-only token. No publication credential, uploader or new downloader is introduced.

The execution command never requests a private consumer output. Work is kept in new external directories and logs remain private. Only the exact aggregate CSV family and receipt pass into the validated directory, after schema, count, key, hash and scope checks. Extra files, private-object claims and symlinks are rejected. Upload paths contain only validated outputs and controlled gate/execution receipts.

## Versioning and remaining limits

The historical first-results freeze binds the complete publisher module. Adding reviewed source URL constants will intentionally cause that historical runner to reject changed current-main bytes. Its original accepted source, freeze and results remain valid records for exact-source reproduction. The old pin must not be silently refreshed. The new VIT freeze must bind final publisher bytes after the separate extension review.

Mocked tests establish rejection behavior, not hosted success or scientific correctness. The complete source tree still requires its final freeze and exact-current-main Strict CI. Source-receive, consumer/output and gate failures have controlled receipts. A pre-admission freeze/path refusal may occur before an execution receipt directory exists; it still fails the CLI and leaves the gate artifact/workflow log. The output validator is a boundary around pinned reviewed code rather than a generic sanitizer for arbitrary consumer receipts.

The private execution-verification.json retains the actual command results; execution-independent-checks.json records the independent challenges and file identities. No source-effect calculation or publication was performed for this review.

## Reviewed identities

| File | SHA256 |
| --- | --- |
| scripts/venomics_vit_run.py | `8c9b70f22a039688afadffec519ba700b838ed701476bb827b331d0e90193945` |
| scripts/tests/test_venomics_vit_run.py | `a13fd8ade7348b0c5946f7d6b6117edbb1e8e74a8d90bad63a8ee120f1d6ed98` |
| .github/workflows/venomics-vit-results.yml | `6a746d03585b0dab6e911748617354a1313aea7a72bb24aea20b6a466e51fe6d` |
| scripts/publisher_strict_gate.py | `e5ec1f66f75efc9989742de69bb7c5d8a904faa4246eed183869a6a8d893295c` |
| scripts/venomics_first_results.py | `8bf4bae43079689cc9c60a6d9c42c39eb22368caf524853816a672b4a3c1e010` |
| tools/hf-release/pyproject.toml | `e5eb1600387118869f6a60fa19ec3be591acb65d03eb053a3cc0af4dcf8a8c47` |
| tools/hf-release/uv.lock | `eff88a13687236d03614d7c3288b67850b4cd3a560b8a8c2dd89a328c86d996a` |
