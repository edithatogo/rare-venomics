# Date and verify the GSE299394 table inventory

The optional export describes three reviewed Silver table identities from
[one engineered cell-line series](cell-line-metadata.md). Each row contains the
filename, SHA-256 and byte count. It contains no participant measurements.
The [Silver notice](../methylation-silver-2026-12-26/NOTICE.md) still governs
use. The processing protocol records an existing transformation. It grants
no general redistribution or scientific authority.

## Create or check a local copy

From the repository root, use the locked publisher environment. The output
directory must be new. The second command reads it without writing.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/assurance_metadata.py --root . --cell-line GSE299394 \
  --out artifacts/gse299394-metadata
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/assurance_metadata.py --root . --cell-line GSE299394 \
  --check artifacts/gse299394-metadata
```

Both commands verify the seven [reviewed inputs](cell-line-review.json),
the review itself, the [historical profile](cell-line-metadata.json) and
the [dated publication record](cell-line-publication-2027-01-01.json).
Each requires the original source bytes. The command rejects symbolic
links below the resolved source root and checks every input digest.
Hard links have no special treatment. Extra output files fail comparison.
The existing `--receipt` modes keep their earlier format and permissions.

## What changed

The [original publishing run](https://github.com/edithatogo/rare-venomics/actions/runs/51935104915)
and the [immutable Hub revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/e1ed5656abb5892102b2dc56f1bd9d7a497017cb)
place publication of these Silver objects on 26 December 2026 UTC. The
preceding revision had none of the five reviewed paths. The original
revision and the 1 January check both had the same five identities. The
comparison used provider digests for the three tables and downloaded just
the two metadata files. The date describes this Silver release. It says
nothing about sample collection, GEO submission or publication of a new
profile.

The export gives 12 project terms explicit identifiers under the Atlas
dataset URL. It marks the publication date as an XML Schema date, the
protocol URL as a URI and the scientific name, taxon identifier and code
license as strings. The version hashes compact, key-sorted JSON without
the version field. The [exact comparison](cell-line-context-2027-01-01.json)
also verifies the reviewed values. A recomputed version alone is insufficient.

## Evidence and limits

MLCommons Croissant 1.1.1 read back all three records and the complete
metadata. PyLD 3.3.0 checked the expanded terms. Both could read all 55
altered copies with recomputed versions. Exact comparison rejected all
55. These checks establish fidelity to the reviewed source. No external
certification is claimed.

Across 44 retained inventories, both earlier formats reproduced the
34 complete registered inventories byte for byte. Nine incomplete
inventories and a separate 21-release archive batch remained ineligible
for this export. The mixed inventory retains seven strict findings by
default and three with [optional context](inventory-context-2026-12-29.md).
It has no common organism, assay or protocol. A08 remains open.
No Hub write, cohort admission or scientific promotion follows from this work.
