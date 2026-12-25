# Envenomation archive qualification

[Issue 398](https://github.com/edithatogo/rare-venomics/issues/398) tracks
18 fixed sources. The intake catalogue registered five files in three releases.
The [current coverage](coverage-2026-12-25.json) adds three reviewed supplements
in a fourth release. Seven sources have at least one verified attachment.
The total number of original files remains unknown for all 18 sources.

The [receiving guide](../bronze-backup-reconciliation-2026-12-19/bronze-receiving-2026-12-25.md)
explains the hosted targets and distinguishes provider listings, file transfers
and complete source inventories. The [article register](../bronze-backup-reconciliation-2026-12-19/article-listings-2026-12-25.json)
records additional media declarations without authorising downloads.

For each source, a reviewed qualification row contains `source_id`, `state`,
`evidence` (an exact source inventory and rights/disclosure review reference)
and `files` (original file references with `release_id`, `path_in_repo`,
`size_bytes` and `sha256`). Allowed states are `pending`, `complete`,
`source_unavailable` and `rights_hold`. A complete review covers every
available original, not just a known supplement or a study accession.
Unlisted sources remain pending. Missing, unresolved and restricted data
must not be described as fully archived. Register only qualified preservation
releases using the existing reviewed manifest and trusted publisher controls.

Run the gate against the exact clean source checkout:

```sh
uv run --project tools/hf-release --frozen python \
  tools/hf-release/envenomation_archive.py --root . \
  --source-revision "$(git rev-parse HEAD)"
```

The JSON report selects only the relevant existing registered releases. Each
release must account for all of its original files, carry no scientific
consumers, and fit the 4 GB initial batch ceiling. The existing publisher
retains its own disk reserve, exact URL, hash, rights and source gates.
Use the `hosted-archive` target of `publish-hf.yml` on trusted main.
The selection command with `--hosted-releases` checks all four manifest
hashes and returns their exact IDs. The shared `publish-inputs` and
`inventory-inputs` steps receive this same list. The archive gate has no
write credentials of its own.

Supply the selected pipeline inventory receipt with `--inventory PATH` to
check the immutable Hub revision and every expected file. Exit code zero
requires complete qualified coverage; a successful partial publication or a
metadata-only catalogue cannot satisfy the gate. The whole-source gate
remains open while full inventories and file-specific approvals are missing.
