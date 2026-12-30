# WHO Mortality Database reference check

[Issue 461][issue] identifies a public snapshot already preserved by
RareBurden. This check keeps a source link. It leaves the
[clinical source census][census] and the separate 18-source inventory
unchanged.

## Check the version and supporting files

Use the existing [public source workflow][workflow] on protected main
with `source` set to `who-reference`. The job uses the locked public Hub
client without credentials. It reads the immutable [September snapshot][hub].
The [producer manifest][manifest] identifies 15 ZIPs and 85,776,511 bytes.
The [producer's earlier readback][assessment] concerns a different commit.
Verify the new run, checkout, attempt and artifact digest separately.

The check first confirms the public dataset identity and the exact directory.
It matches the manifest to the reviewed SHA-256 and reads the attribution
notice. Only four ZIPs supply context for a later coverage review. The
documentation, availability, country codes and notes total 1,083,315 bytes.
For each, the job compares the compressed bytes and checks the single member
against its declaration. It hashes the member without writing it to disk.
It never evaluates spreadsheet content or opens a document viewer.

## Read the receipt

Use the single `who-reference.json` file in the Actions artifact. Match the
source revision, run ID and attempt. Require a passing job and
`reference_checked`. Preserve the failed stage and any partial observations
on a hold. The source must still be public, enabled and ungated. A
missing or changed object, damaged ZIP or interrupted transfer stops
the check. The metadata request uses a 30-second client timeout.
Client and operating system timeouts produce `provider_or_file_error`.
The four-minute deadline for all reads produces `provider_timeout`.
A pre-existing timer stops the check before the first request.

The receipt records an HTTP status only when the client supplies one.
It excludes response text and source payloads. The matched row count
describes agreement between the manifest and the directory. The four
byte checks have separate results.

- `declared_sha256` comes from the fixed manifest.
- `listed_lfs_sha256` comes from storage metadata when present. A null
  value leaves only the listed size for an unselected object.
- `observed_sha256` and `member_sha256` cover only the four downloaded
  supporting ZIPs. The other eleven archives remain at the source.

The notice digest does not settle WHO or contributing-country permissions.
Review permitted use, coverage, registration versus occurrence, missing
years, coding, age and population definitions before using any estimates.
No mortality count, incidence, patient linkage or cross-source comparison
follows from the file inventory. This check grants no publication or
scientific admission.

[issue]: https://github.com/edithatogo/rare-venomics/issues/461#issuecomment-7996830451
[census]: ../../../conductor/tracks/t08-graphrag-factorial/public-source-census-2026-12-23.json
[workflow]: ../../../.github/workflows/v01-public-source.yml
[hub]: https://huggingface.co/datasets/edithatogo/rareburden-open-sources/tree/0dae8d3c4ac642cdee6b7ee34e46d9bd84919b66/data/who-mortality/2026-09-05
[manifest]: https://github.com/edithatogo/rareburden-commons/blob/2726b3140459ca3c773e5c23005d45193bc23c41/docs/who-mortality-source-manifest-2026-09-05.json
[assessment]: https://github.com/edithatogo/rareburden-commons/blob/2726b3140459ca3c773e5c23005d45193bc23c41/docs/source-acquisition-assessment-2026-09-04.yml
