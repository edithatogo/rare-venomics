# Catalogue toolkit source preview

The [published `v0.1.0-alpha.1` release][preview-release] includes all 14
catalogue files, all its tests, their two small reference projections, and the
archive verifier. Its source is commit
`4da47a7cdea5ff0b85e11957d8a7c367718939af`, published on 16 December 2026.
[Zenodo preserves that exact release ZIP][preview-doi].

The [manifest](software-release-manifest.json) identifies every selected file
in this checkout. Use the manifest from the tagged snapshot to verify the
released archive. Later metadata and badge updates do not replace its source.

[preview-release]: https://github.com/edithatogo/rare-venomics/releases/tag/v0.1.0-alpha.1
[preview-doi]: https://doi.org/10.5281/zenodo.25273637

## Source archives and complete checkouts

**GitHub Download ZIP and generated source ZIPs/tarballs contain this preview
for commits carrying these attributes.** This affects branch, commit and tag
archives, not only this release. For the complete research repository and
development harness, use:

```sh
git clone https://github.com/edithatogo/rare-venomics.git
```

Clones and Actions checkouts retain the full tracked project. Historical
commits retain their own attributes. Archive consumers needing a full checkout
must switch to a clone. Relative links in the component's historical README
may require qualification records available only in the complete repository.

## Build and test

Use official Rust **1.95.0**. From the extracted enclosing directory:

```sh
cargo +1.95.0 build --locked --manifest-path tools/catalogue/Cargo.toml --bins
cargo +1.95.0 test --locked --manifest-path tools/catalogue/Cargo.toml
```

The lockfile pins dependencies; an initial build needs registry access.
Dependency source/binaries are not bundled. All catalogue tests are included,
including the ontology tests using the five-row crosswalk and five HGNC records.
The component remains version `0.1.0`, with `publish = false`; the alpha version
identifies this source preview. No binary or registry package is supplied.

The [component guide](tools/catalogue/README.md) documents schemas and bounds.
Built executables are under `tools/catalogue/target/debug/`; each accepts
`--help`:

- `rare-omics-catalogue`: accession register, output and response-cache
  directories.
- `sample-contract`: local sample declaration JSON.
- `ontology-context`: assay JSONL, disease TSV, mapping JSON, optional HGNC
  JSON.
- `pgx-reference`: qualified reference JSON, SHA-256, version and
  lookup/replay arguments.

Use explicit paths to qualified inputs. Historical examples of assay catalogues,
mapping registries and cached responses require the full repository and their
source records. PGx tests use invented tables; no PharmCAT/PGxCorpus table is
included. Tests and software execution do not establish source rights,
scientific admission or clinical suitability.

## Rights and attribution

Original software and project-authored release documentation retain
[Apache-2.0](LICENSE). The reference projections keep their own source terms;
see the [exact-path rights assessment](research/qualification/assurance-followthrough-2026-12-16/source-archive-rights.md).

- The disease crosswalk selects five mappings from **MONDO, Monarch Initiative,
  release 2026-07-06**, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Source statements were selected and represented as this table; this is not
  the original full ontology. Preserve attribution and source/version columns.
- This software uses **Human Phenotype Ontology Consortium** resources,
  ontology release **2026-09-01**, annotation internal version **2026-09-02**.
  Preserve acknowledgement, citation, version and
  [HPO integrity terms](https://human-phenotype-ontology.github.io/license.html).
  HPO columns are original aggregate counts; no vocabulary or annotation file
  is redistributed or modified. Reference: Köhler et al., *The Human Phenotype
  Ontology project: linking molecular biology and disease through phenotype
  data*, [doi:10.1093/nar/gkt1026](https://doi.org/10.1093/nar/gkt1026).
- The HGNC projection selects five **HGNC, HUGO Gene Nomenclature Committee,
  University of Cambridge** records from **6 October 2026**, under
  [CC0](https://www.genenames.org/about/license/). Preserve its source
  generations, hashes and withdrawn-record result. Attribution:
  [HGNC, RRID:SCR_002827](https://scicrunch.org/resolver/SCR_002827).

OMIM identifiers remain source-attributed MONDO mappings; no OMIM prose or
independent OMIM licence is inferred. Apache-2.0 does not relicense external
reference fields. This scope does not establish whole-project REUSE or SLSA.

## Verify an archive

Use Python **3.11+** and its standard library. Obtain the manifest and verifier
independently from the reviewed source commit; trusting both from the same
untrusted ZIP does not authenticate it. Separately verify the tag's commit.

```sh
python3 scripts/software_release.py check-tree
python3 scripts/software_release.py check-zip --archive /path/to/source.zip
```

`check-tree` checks selected files while permitting a full checkout.
`check-zip` requires exactly the selected files under one enclosing directory.
It rejects extras, omissions, duplicate/unsafe paths, symlinks/nonregular or
encrypted members, unexpected directories and content/mode mismatches. It does
not extract or publish. Its JSON receipt records byte identities while leaving
source authentication, rights and scientific admission outside its claim.

The manifest lists itself with null size/digest to avoid a circular hash. Its
archived bytes must equal the independently supplied manifest exactly; the
receipt records their actual SHA-256. All other files have explicit sizes and
SHA-256 digests. Compare member identities as well as retaining the observed
ZIP size/digest: GitHub may change compression without changing file contents.

After a reviewed change to a listed file, run
`python3 scripts/software_release.py refresh` and review the manifest diff.
Refresh updates identities for the existing list only; it does not discover
paths, change rights descriptions, upload, tag or publish. Preserve the full
protected integration and receiving process before release.
