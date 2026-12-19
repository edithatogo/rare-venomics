# Source and licence notice

This package is licensed **GPL-2.0-only**, as declared in its own Cargo manifest
and LICENSE. It does not inherit the enclosing workspace's Apache-2.0 licence.
The package is unpublished and has no Rust dependencies.

## Adapted method sources

The mapping, fractional-count, PWF, set and receiving semantics are based on
missMethyl 1.44.0, authored by Belinda Phipson and Jovana Maksimovic, with the
contributors named in the original source. The inspected release declares
GPL-2, not GPL-2-or-later.

- Repository: <https://github.com/bioc/missMethyl>
- Revision: 3ca88f7dada1aece92cf3f9776eaf50ac010471e
- R/gometh.R: 38e2798e6aff380a71123dbf84cfc7508429ecbf
- R/gsameth.R: 3fd70d39460b2248f7063bc8ac03ff890d9c549a
- R/getMappedEntrezIDs.R: ab5cf5b864a224f2e7acb8f74e993b641e2f73e2
- DESCRIPTION: 8e5f37bac714ca96438e9807f8a019a668e732cd

The tricube moving-average implementation follows the algorithm in limma
3.66.0, by Gordon Smyth and Yifang Hu. That package permits GPL version 2 or
later; the compatible version 2 terms apply to this adaptation.

- Repository: <https://github.com/bioc/limma>
- Revision: 1c4b97114f1fd662b4a4b609cba4ebab72654822
- R/tricubeMovingAverage.R: 3b4b660ba776d3e487982e5400f208f6f27fce54

The frozen local reference contract is
research/contracts/meth-enrichment-reference-v1.json. Its historical scope
and negative findings remain evidence; this new package does not rewrite that
contract's creation-time statements.

## External native boundary

BiasedUrn 2.0.12 declares GPL-3. Its source has **not** been translated,
linked or vendored into this GPL-2.0-only crate. The original R process
produces the explicit tail exchange. The safe-Rust weighted-urn recurrence
is independently derived from sequential weighted sampling without
replacement and is labelled a bounded diagnostic, rather than a port of
BiasedUrn.

Native annotation, alias resolution, GO membership and metadata remain external
resources. The hosted exporter records each installed package's version and
licence, the annotation object and source hashes, and the Reactome v98
CC0-1.0 resource hash. The output includes original native function definitions
for reference provenance; those artifacts retain their originating package
licences and are not Rust library code.

No GPL-2-only implementation is linked to an Apache-2.0 or GPL-3 dependency by
this package. Any future distribution, FFI, dependency or combined-binary
change must preserve this explicit licence boundary and the upstream notices.
