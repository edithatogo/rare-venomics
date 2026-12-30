# Reading the rights and version of the release inventory

The optional `--inventory-context` export identifies the public metadata
for a specific set of release records. Its rights notice tells a reader to
check the terms for each source. The Apache-2.0 license applies to the code.
It grants no permission to redistribute datasets. The export records
`admits_real_cohorts` and `promotes_a08` as false.

## Reproduce the check

Use the [archive procedure](README.md) to verify a publisher inventory,
its source revision and its manifests. The
[record](inventory-context-2026-12-29.json)
pins the two inputs, the [exporter](../../../scripts/assurance_metadata.py)
and the expected file hashes. Run the exporter from its reviewed checkout.
Set `SOURCE_CHECKOUT` to the distinct checkout of the recorded source,
`ARCHIVE` to the verified inventory directory and `DESTINATION` to a
new directory. Use absolute paths and prepare the frozen dependency
cache before working offline.

```sh
uv run --offline --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/assurance_metadata.py --root "$SOURCE_CHECKOUT" \
  --receipt "$ARCHIVE/inventory.json" --inventory-context --out "$DESTINATION"
uv run --offline --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/assurance_metadata.py --root "$SOURCE_CHECKOUT" \
  --receipt "$ARCHIVE/inventory.json" --inventory-context --check "$DESTINATION"
```

Keep exactly `release-inventory.json` and `croissant.json` in this directory.
For the [earlier format](external-validation-2026-12-28.md), omit the flag
from both commands and use a separate directory. Both default outputs
reproduced their earlier bytes. The flag changes only `croissant.json`.
The read-only check reconstructs the two files from source. A different
export mode, extra file or substitution fails the check.

## What changes

The version starts with `1.0.0+sha256.`. The suffix is the lowercase
SHA-256 of the public Croissant document before adding its version. Use
Python JSON with sorted keys, the default ASCII escaping, compact separators
and no final newline, encoded in UTF-8. Compare the complete identifier
for equality. Build metadata does not establish which version came first.
The file hash in the record also covers the version and output formatting.

The context maps seven project terms to distinct fragments of the dataset
URL. The first trial left those terms in the Schema.org vocabulary.
Encoding the whole object as a JSON literal avoided that problem but the
external reader wrote the nested object as text. With explicit term
mappings the reader preserved the object, including each boolean. Expansion
preserved the other predicates. These project terms describe the local
rights and admission decision. They make no claim of standards approval.

## Evidence from 29 December 2026 UTC

| Run | Source | Releases | Values checked | Changes rejected |
| --- | --- | ---: | ---: | ---: |
| [52446434591][first] | `dfcf6133` | 67 | 536 | 618 |
| [52626315799][second] | `14e56508` | 67 | 536 | 618 |

Each inventory contained 1,079 manifest entries. The plans matched.
Across the two eight-column tables, 67 manifest URLs changed with the
source revision and 60 Hub revisions changed with the inventory. The
seven reused releases retained their pinned Hub revisions. Those 127
differences explain the change in the table. Both publisher jobs succeeded.
The separate [reference check][reference] on the second Git revision
failed twice during R setup. It receives no credit from this comparison.

For each export we changed one cell at a time, then tested changes to
term mappings, rights, admission flags, version and document structure.
Of 618 mismatches, 610 passed the repository core schema check. Exact
reconstruction rejected all 618 even when the altered content carried
a fresh hash. In a separate expansion check, dropping or redirecting each
of the seven terms gave 14 distinct changes.

With networking disabled, MLCommons Croissant 1.1.1 on Python 3.12.16
read back all 536 values per export. It accepted 536 individual wrong
values that source comparison caught. It rejected two missing-column
and two extra-column cases. PyLD 3.3.0 verified the expanded terms.
The reader warned about the absent recommended publication date.
The RDF library also reported a deprecation warning.

Strict BioCroissant still reports three gaps for the mixed inventory.
There is no common organism, assay type or protocol reference. The
earlier default export retains all seven findings. Do not infer shared
biology or rights from an individual release. The offline check accessed
no participant values, published nothing and leaves A08 open.

[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52446434591
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52626315799
[reference]: https://github.com/edithatogo/rare-venomics/actions/runs/52626315704
