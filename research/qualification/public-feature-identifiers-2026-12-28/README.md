# Public gene identifiers for Layer 1

The [reviewed index](index.json) connects two **published feature maps**
to the HGNC authority. An Entrez key and a CPIC workbook symbol can now
be checked against the same edition. This is a name lookup. It gives
no evidence that two studies share a specimen, person, exposure, response
or clinical indication.

| Public map | Keys | Exact | Ambiguous | Unmatched | Controls | Withdrawn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Expression | 25,132 | 24,469 | 1 | 570 | 92 | 0 |
| CPIC reference | 16 | 15 | 1 | 0 | 0 | 0 |

Both projections together have 24,470 distinct exact HGNC IDs. Fourteen
IDs occur in both. The five earlier expression assignments agree. The
other 24,464 exact expression matches are additional reference context.
The original [Silver tables][receipt], their earlier mapping holds
and the missing gene–drug table decision remain unchanged.

## How to look up a key

From the repository root build the metadata graph, then use the reader
with the same checkout. The second command reads four pinned public
objects into memory. It outputs an aggregate verification receipt.

```sh
graph="$(mktemp)"
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/layered_hybrid_graphrag.py build --out "$graph"
uv run --project tools/hf-release --frozen --python 3.15.2 \
  --with pyarrow==26.0.1 python scripts/layered_hybrid_graphrag.py \
  verify-genes --snapshot "$graph"
rm -- "$graph"
```

To query, add one of the following options to the second command. The
reader sends the same four requests regardless of the requested key.

- `--hgnc HGNC:7133` asks for exact occurrences of an approved identifier.
- `--expression-id 8085` asks for an original Entrez key. An ERCC control
  key also works.
- `--cpic-symbol` takes one case-sensitive workbook symbol.

`verified` refers to both complete projections. A key absent from the
requested map yields an empty `matches` list. A present key with an
unresolved assignment retains its status and a null `hgnc_id`. Count
only `exact` as a binding. No result here can update the Silver source,
qualify a biological comparison or authorize a scientific execution.

## Evidence and matching rules

The two publication receipts bind their full object paths, sizes,
hashes and immutable Hub revisions. Read only the two
`feature_entity_map.parquet` files. The [authority record][registry] pins
the approved and withdrawn TSVs of 6 October 2026 to individual object
generations. Both are CC0 1.0. Credit HGNC, HUGO Gene Nomenclature
Committee at the University of Cambridge, RRID:SCR_002827. The
[original review][reviewed] covers the five earlier references.

The [reader][reader] checks all four hashes before interpreting the
corresponding objects. It accepts a unique current HGNC ID for an exact
Entrez key. It treats ERCC rows separately. The withdrawn register has
no Entrez column, so a missing Entrez match does not establish withdrawal.
For a workbook it requires the current symbol verbatim. A withdrawn
spelling or a previous name or alias of a different approved ID prevents
a match. Using aliases to rescue the single ambiguous workbook would
inflate the count of common identifiers to 15.

Each relation includes all keys. Sort lexicographically by the original
text key. Encode the triples `[key, HGNC ID or null, status]` as one compact
UTF-8 JSON array without a trailing newline. Compare counts, byte length
and SHA-256 to the index before returning any result. The graph stores
two release-to-authority edges with the status
`identifier_context_only`. The graph does not store a second copy of the
relations. These edges stay out of confirmed neighbour lists. Lookups
that cannot reconstruct the projection fail without returning matches.

## What the checks establish

The [local comparison](review.json) covers both directions of lookup.
All 176 ordered result lists for 44 existing questions matched across
identifier, lexical, hash projection and hybrid modes. This check uses the
deterministic graph. Learned-model relevance has its own execution and
review. All 450 metadata decisions retained their dispositions, including
300 held pairs. All cache IDs changed. An older snapshot and its cache
stay bound to the source that produced them.

The local receipt preserves the implementation used for that comparison.
A later failure test caught an unclosed body when opening a URL raised
an HTTP error. The reader now closes it without reading the response.
Both a successful close and an error during cleanup return the same
generic failure. The check uses an invented response. The current
package pins the revised reader and tests. Rebuild all dependent
identities and retain the original comparison as historical evidence.

For hosted verification, dispatch the [existing orchestrator][workflow]
on accepted main with `qualify_gene_identifiers` selected. Leave intake
and numerical replays off. The read-only graph job first checks the
Silver tables, then verifies the two public identifier relations.
A passing lookup step retains one aggregate JSON file in the separate
`public-identifiers-<commit>-<run>-<attempt>` artifact for 14 days.
Compare the run, attempt, source, provider artifact ID and ZIP digest,
the inner file hash in the job log, the exact index and the initial graph
digest. That graph is retained as `graphrag-metadata-snapshot.json` after
the historical result families are attached.

A skipped, missing or failed check supplies no verification. A local
test with fixture run numbers cannot establish provider execution.
The protected graph, its publication and cache replay each need their
own receiving evidence. The remaining modality mappings, specimen links
and study decisions stay open in the [plan][plan].

[receipt]: ../silver-multimodality-2026-12-26/publication-receiving-2026-12-26.json
[registry]: ../../registries/hgnc-gene-references.json
[reviewed]: ../hgnc-context-2026-11-25.md
[reader]: ../../../scripts/silver_gene_identifiers.py
[workflow]: ../../../.github/workflows/medallion-graphrag-orchestrator.yml
[plan]: ../../../conductor/tracks/t08-graphrag-factorial/plan.md
