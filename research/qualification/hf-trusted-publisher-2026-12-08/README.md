# Trusted Publisher acceptance — 8 December 2026

The fixed V01 public metadata release is now published. This closes the
credential/upload/read-back gap for those six objects; the historical
static-token
failure remains in its original receipt. Clinical source access and scientific
admission are separate.

## Observed identities

1. Evidence: Reviewed implementation

   Identity: [PR #148](https://github.com/edithatogo/rare-venomics/pull/148),
   head `67a68cc2f514cf3a0c9a5616cd9b6e0c7315b09e`

2. Evidence: Receiving source

   Identity: `3a5da8abf8f0086d30fee682d31c1d4d8c8d62b3`

3. Evidence: Receiving tree

   Identity: `357ad45c7e17fee0aaa3eddf6886ccdfca1fdaa4`

4. Evidence: Receiving Strict CI

   Identity:
   [47844483363](https://github.com/edithatogo/rare-venomics/actions/runs/47844483363),
   success

5. Evidence: Actual publication

   Identity:
   [47845259340](https://github.com/edithatogo/rare-venomics/actions/runs/47845259340),
   job `146719243111`, success

6. Evidence: Hub revision

   Identity:
   [`f1d26042e9b1c4d087b84ef709ba5bbab3811e94`](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/f1d26042e9b1c4d087b84ef709ba5bbab3811e94)

7. Evidence: Manifest SHA-256

   Identity: `4e0fcc255351e5b557d731916413d55e8dd5bb61789733c1c1cb99ecb97db7b6`

8. Evidence: Retained CI artifact

   Identity: `16071402925`, 2,129 bytes, two unique CRC-valid members

9. Evidence: Artifact SHA-256

   Identity: `5cc339fd010963f8f2bc5eadf5cf536fa4fff45996f7dbb764f9a9004a4878de`

The actual job used the existing official `huggingface-hub==2.4.0` client,
repository-scoped OIDC for `datasets/edithatogo/rare-omics-atlas`, successful
exact-main Strict CI and `--no-overwrite`. All four selected public
metadata/aggregate objects plus manifest and provenance passed immutable
size/blob-identity read-back. No raw source fetch was selected by this release.

[dry-run.json](dry-run.json) and [publication.json](publication.json) retain
the downloaded receipt values, including every local SHA-256 and remote Git
blob identity. JSON formatting is normalised here; the original ZIP identity is
recorded above. The upload receipt reports `published_verified`, rather than a
skipped-job or planning status. An independent receiving observation is also
[recorded on the
PR](https://github.com/edithatogo/rare-venomics/pull/148#issuecomment-7485892020).

## Consequence for the next increment

The owner has separately authorised the reviewed input → analysis → output
pipeline. Reuse this exact trusted workflow identity. Additional manifests,
generated-output validation, scientific methods and actual transfers require
their own acceptance; this small metadata run is not evidence of a completed
large-archive mirror or scientific analysis. Original project code is
Apache-2.0; each dataset retains its own rights and attribution.
