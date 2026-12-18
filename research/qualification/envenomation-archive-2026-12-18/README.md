# Envenomation archive qualification

This is the read-only selection and completeness gate for issue #398. The
immutable intake catalogue remains the list of all 18 sources; its known five
original supplementary objects are resolved through their three registered
input releases. The initial qualification file has no completed inventory
reviews. It does not authorize any additional raw data publication.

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
The intended next integration is a single dispatch through `publish-hf.yml`
using the selected release IDs with the existing `publish-inputs` and
`inventory-inputs` commands. The gate neither transfers data nor acquires
credentials. No second publication workflow is introduced here.

Supply the selected pipeline inventory receipt with `--inventory PATH` to
check the immutable Hub revision and every expected file. Exit code zero
requires complete qualified coverage; a successful partial publication or a
metadata-only catalogue cannot satisfy the gate. Source acquisition, actual
rights review, workflow integration and the live hosted run remain open.
