# Source-bound Hugging Face publisher

This operational Python boundary uses the **official `huggingface_hub` client**
for publication, including its supported large-file transport. It does not
implement an upload protocol or introduce Python into the scientific analysis
path. The source manifest is the complete release allowlist.

## Install and verify

Python **3.11 or newer** is required because the selected `httpx2[socks]`
transport version requires it. The initial local qualification uses CPython
3.15.2. A different runtime must run the tests and dry-run before publication;
supported syntax alone is not execution evidence.

From the repository root:

```sh
uv sync --frozen --project tools/hf-release --python 3.15.2
uv run --frozen --project tools/hf-release python -m unittest discover \
  -s tools/hf-release/tests -v
uv run --frozen --project tools/hf-release python tools/hf-release/\
publisher.py \
  --manifest research/releases/2026-11-22/manifest.json \
  --root . \
  --data-root /path/to/atlas-source-cache \
  --receipt /path/to/hf-release-dry-run.json
```

The default is **dry-run**: verify every allowlisted local object and prepare
the exact generated metadata, without calling the Hub. `--fetch-sources`
additionally retrieves missing allowlisted public GEO archives over HTTPS. It
preserves original bytes, bounds downloads by the declared size, verifies
SHA-256, and promotes a verified `.part` file. Existing mismatched files or
pre-existing partials are rejected instead of replaced. A partial created by a
failed invocation is cleaned up. Source redirects are rejected because exact
URLs are part of this bounded release contract.

The cache can be any explicitly selected data root. Raw bytes remain outside
Git. The generated receipt must be distinct from the manifest, publisher and
selected inputs; symlink paths are rejected.

## Publish the reviewed checkout

Once the manifest, metadata, publisher and lockfile have been committed, use a
real Git checkout at that reviewed revision. Supply its full 40-character
lowercase SHA:

```sh
uv run --frozen --project tools/hf-release python tools/hf-release/\
publisher.py \
  --manifest research/releases/2026-11-22/manifest.json \
  --root . \
  --data-root /path/to/atlas-source-cache \
  --source-revision FULL_REVIEWED_GITHUB_COMMIT_SHA \
  --receipt /path/to/hf-release-upload.json \
  --fetch-sources \
  --upload
```

The official client reads existing Hugging Face authentication from its
supported environment/cache. This script accepts no token argument and never
prints credentials or data contents. Use the repository's trusted manual
workflow or a qualified authenticated execution environment. The script does not
register GitHub runners or configure credentials.

Before a Hub mutation, upload mode requires matching Git `HEAD`, tracked and
clean selected metadata/manifest/publisher/lockfile, and verified local
sizes/hashes. The target is the explicitly named public dataset
`edithatogo/rare-omics-atlas`. An existing private target is refused; the script
does not change its visibility. A missing target is created publicly only in
upload mode.

One official `create_commit` call receives exactly the allowlisted additions
plus two generated release records. The observed Hub parent commit is supplied
as `parent_commit`, so a concurrent change makes the operation fail. No folder
glob, deletion, or unrelated account/repository update is performed.

For the new one-shot public metadata lane, `--no-overwrite` additionally refuses
to create a missing repository and checks the six selected paths against the
same immutable parent used for the guarded commit. If any exists, only exact
verification of all selected objects, including the generated provenance,
succeeds without a write (`already_published_verified`,
`hub_verified_revision`); partial or differing releases fail closed. A replay at
a different source revision may legitimately hold because provenance differs.
This option leaves the historical/manual release behavior unchanged. The
[Trusted Publisher V01 job](../../.github/workflows/publish-hf.yml) pins the
reviewed manifest SHA-256, requires successful exact-main Strict CI, excludes
`--fetch-sources`, and does not repeat on ordinary main updates. Its
repository-scoped OIDC resource is selected only for the upload step.

After commit, the script requires a full immutable Hub revision and queries
every selected object's metadata at that revision. Every ordinary Git file of
at most **10 MiB** also requires a public SDK download at the same revision,
an exact size match and a SHA-256 match against the expected payload. The
downloaded bytes must also reproduce the provider's canonical Git blob object
ID; any known expected Git object ID is checked before downloading. The
receipt records `download_sha256` and the observed SHA-256. SHA-1 remains solely
the Git object-identifier comparison; it does not replace content SHA-256.

LFS objects retain the existing size and LFS SHA-256 metadata checks. Ordinary
Git objects larger than 10 MiB are rejected, including those with a known Git
object ID. For eligible ordinary files, the cached file must have the expected
size and the reader requests at most that size plus one byte. This bounds the
local read after the SDK download; it does not separately cap network-transfer
bytes. The SDK may reuse its immutable-revision cache, and the returned bytes
are rehashed on each verification. A verification failure retains the observed
Hub commit in the failure receipt so publication cannot be mistaken for an
operation that never occurred. The [assurance preparation
record](../../conductor/tracks/t00-assurance/plan.md#10-december--publisher-readback-hardening-preparation)
separates the observed read-back checks from pending hosted receiving gates.

## Manifest contract

Version 1 records `repo_id`, `release_id`, and `objects`. Each object has
`path_in_repo`, `kind`, `size_bytes`, `sha256` and a nonempty
`redistribution_basis`.

- `metadata`: `source_path` is a canonical relative path under `--root`.
- `source_archive`: `cache_path` is under `--data-root`, with a matching GEO
  `accession` and exact HTTPS source URL on `ftp.ncbi.nlm.nih.gov`.

Absolute/traversing/aliased paths, symlinks, duplicate destinations, unsupported
kinds/sources and hash/size mismatches fail. The implementation does not infer
permission from a URL; the reviewed manifest records the source-specific release
basis.

The script adds the exact original manifest bytes at
`releases/{release_id}/manifest.json`, and deterministic provenance at
`releases/{release_id}/provenance.json`. Those reserved paths cannot occur in
the input object's destinations. Provenance contains the reviewed GitHub
revision, manifest and publisher hashes, and selected object hashes; its own
hash is recorded in the external receipt, avoiding a circular checksum.

The existing account estate registry is updated separately after
publication/read-back. This publisher neither republishes every source in the
catalogue nor treats medallion promotion as scientific qualification or expanded
distribution rights.

## Registered releases and temporary source storage

The [registered-input pipeline](../../research/experiments/README.md) reuses
this publisher for serial releases. To discard temporary source downloads
after their own release passes immutable remote verification, use the explicit
`pipeline.py publish-inputs --discard-verified-source-cache` option alongside
`--fetch-sources --upload`. The existing hosted pipeline enables it; the
standalone publisher and pipeline default retain source files.

Only files exclusively created by that invocation are eligible. The pipeline
records their file identity after validation and requires it to remain unchanged
before deletion. Matching pre-existing files, reused remote objects, dry-run
downloads and unsuccessful upload/read-back attempts remain. Removal is bounded
to those exact cache paths; it never recursively clears a directory. If a file
changes, disappears or cannot be removed, the per-release
`source_cache_cleanup` receipt records that outcome separately from successful
remote publication. It reports newly fetched and removed file/byte counts and
measures free space after cleanup where available.

Each release still requires measured free disk space for its missing originals
plus the existing two-billion-byte reserve. Failed cleanup therefore cannot
bypass the next release's capacity check. The [source delivery package
contract](../../research/experiments/source-delivery.md) combines related
source selections and receiving evidence without a PR for every temporary
download wave. Neither cleanup nor successful preservation admits a scientific
consumer.

## Dependencies and checks

`huggingface-hub==2.4.0` provides the Hub API and upload transport.
`httpx2[socks]==2.16.2` enables the observed SOCKS proxy configuration through
the transport's supported extra. Both and their transitive packages are pinned
by `uv.lock` against public PyPI. The native `hf-xet` package remains an
official client dependency; no replacement upload engine is written here.

Tests cover malformed/duplicate paths, unsupported URLs, wrong hashes/sizes,
symlink rejection, generated-file collisions, deterministic provenance, actual
clean/mismatched/dirty Git checkout behavior, private-target refusal, exact
parent-guarded commit selection, immutable-revision read-back, Git/LFS hash
mismatches, retention of an observed commit after postcheck failure, partial
cleanup and preservation of existing mismatched inputs. Fake Hub calls test the
contract without publishing test files. Actual upload acceptance additionally
requires its observed remote receipt.

Official references: [upload
guide](https://huggingface.co/docs/huggingface_hub/guides/upload), [HfApi
reference](https://huggingface.co/docs/huggingface_hub/package_reference/hf_api),
and [GEO download
documentation](https://www.ncbi.nlm.nih.gov/geo/info/download.html).

## Trusted Publisher: hosted V01 metadata

Owner reports configuring the Hugging Face dataset Trusted Publisher for
`edithatogo/rare-venomics`, branch `main`, workflow `publish-hf.yml`, write
access. The settings themselves are not readable through the connector; actual
token exchange and immutable six-object read-back are the acceptance test. The
[official documentation](https://huggingface.co/docs/hub/en/trusted-publishers)
and pinned `huggingface_hub` 2.4.0 [authentication
implementation](https://github.com/huggingface/huggingface_hub/blob/v2.4.0/src/huggingface_hub/utils/_auth.py)
support native OIDC through `HF_OIDC_RESOURCE`, with a short-lived
repository-scoped token and no stored HF secret or fallback on exchange failure.
The existing publisher already uses the official client; no runtime dependency
or custom exchange helper is added.

The [existing publish-hf workflow](../../.github/workflows/publish-hf.yml)
contains the separately scoped hosted job, scoped to the exact reviewed V01
manifest and trusted main with successful exact-revision Strict CI. The first
marker-introduction receiving-main push activates it once; later routine main
pushes do not republish. For a manual trusted-main run choose release
`2026-11-25-v01` and target `hosted-v01`. The legacy owner-device path remains
separate. The hosted job pins the manifest SHA-256, runs locked tests and
credential-free dry-run, uses `id-token: write` only on the hosted job and sets
`HF_OIDC_RESOURCE=datasets/edithatogo/rare-omics-atlas` only on the upload step.
The publisher's no-overwrite, exact clean checkout, parent commit and immutable
read-back gates remain unchanged. No PR-triggered publishing, token logging, raw
downloads, broad future release selection or change to scientific admission. New
generated provenance reflects the actually qualified activation revision; old
failed receipts remain historical.

Acceptance (T09/V01, existing issues #30 and #15): require exact-head
native-hook/Strict CI, privacy/dependency/coverage and independent review before
merge; verify actual receiving main, run and inspect the hosted OIDC job and its
aggregate receipts, confirm all six remote paths/hashes at returned Hub
revision, then reconcile existing milestones and estate metadata. A green
skipped job is not publication. A missing or mismatched claim, denied write,
partial/differing release or missing receipt remains held. Only after this
canary should other rights-cleared manifests be separately approved for episodic
publication; no blanket auto-upload, no expanded human-data route, no new
orchestration engine. The earlier public V01 workflow is retired to a manual
information-only entry. The existing Trusted Publisher and self-hosted manual
targets remain the execution routes; historical static-token failure receipts
are preserved.

### Publication prerequisite and trigger consolidation (10 December)

Main pushes now start a separate read-only wait for successful Strict CI on the
exact current main before any hosted publisher job starts. Wrong source,
workflow, repository or event; an unsuccessful or unknown result; source
advancement; API failure; and timeout all block that invocation. The existing
six-hour schedule and manual input selectors remain unchanged. A failed gate can
be retried through the existing publisher workflow after Strict succeeds. The
[owning assurance
record](../../conductor/tracks/t00-assurance/plan.md#10-december--publication-trigger-remediation)
distinguishes this implementation from actual hosted and receiving
qualification. V01's six-object publication/read-back was already
[received](../../research/qualification/hf-trusted-publisher-2026-12-08/README.md);
retiring its duplicate legacy automatic route does not republish those objects
or introduce a new activation marker.
