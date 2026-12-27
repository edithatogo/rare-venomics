# T02 synthetic transfer qualification

The [test record](synthetic.json) covers a generated selected40 fixture.
The real CpG comparison and its admission remain unchanged. The wider
regional and pathway programme still requires approved inputs, calibration,
a method decision and its own N1 freeze.

## What the receiver verifies

Freeze the region coordinates, ordered probes, measured genes, pathway
members and competitive background in discovery before using replication.
Ignore extra replication genes. Hold a pathway if measured members or
the measured complement are missing. Include every such hold in the
Benjamini–Hochberg family. Exclude a zero statistic on either side from
directional comparisons while retaining any valid test.

| Synthetic family | Size | Discovery tested | Replication tested | Paired |
| --- | ---: | ---: | ---: | ---: |
| Regions | 5 | 3 | 2 | 2 |
| Pathways | 3 | 2 | 0 | 0 |

Two regions are singletons in discovery. Only one further region loses
required probes in replication. Two pathways lose complement genes G6
and G7. The remaining pathway is too small in both cohorts. Directional
concordance is undefined because no pathway pair is eligible.

A fresh in-process replay uses the sealed synthetic input. Its manifest
must agree with all four output digests. A control changes a discovery
probability and recomputes adjusted values, the transfer report and all
dependent hashes. Only the input replay detects this consistent edit.
The [review](review.json) records repairs and remaining interpretation
limits. Both executions share the same numerical implementation.

## Reproduce from the repository root

Use the locked release environment and a fresh output directory.

```sh
export PYTHONPATH=scripts PYTHONWARNINGS=error
work=$(mktemp -d)
python scripts/t02_regional_pathway_runner.py qualify \
  --out-dir "$work/qualification"
python scripts/t02_selected40_bundle_builder.py verify-roundtrip \
  --output-dir "$work/synthetic"
python -m unittest scripts/tests/test_t02_regional_pathway_runner.py \
  scripts/tests/test_t02_regional_pathway_inference.py \
  scripts/tests/test_t02_selected40_bundle_builder.py
```
