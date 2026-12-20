# Native reference archive attribution companion

## State and exact original

This is a source-attribution companion for the unchanged original P1 archive.
It is held pending hosted source-metadata receiving, exact exported-byte
comparison, and independent source-specific preservation review.
`reviewed_for_publication`, `redistribution_qualified` and
`publication_eligible` are false in `archive-companion.json`.
This contribution neither invokes a publisher nor records durable retention.

The original is GitHub Actions artifact **17315793746** from
[run 50502417613](https://github.com/edithatogo/rare-venomics/actions/runs/50502417613),
attempt 1, source revision
`54cb5d777e10d3448d691fe15fff978f0874abef`, workflow
`.github/workflows/performance-rust-qualification.yml`.

- Original ZIP: 9,739,595 bytes.
- Original ZIP SHA256:
  `240462da13233675eea550b81d35a0b5e8bc80b692e03e0ccc94d44ce019fbd7`.
- Original inventory: 137 unique regular members, 65,955,204 expanded bytes.
- Largest original member: `set-membership.tsv`, 54,255,195 bytes.

The adjacent JSON records the exact path, byte size, CRC32 and SHA256 of every
member, along with the relevant component and transformation references.
The complete ZIP and all original member bytes remain unchanged. This notice,
the JSON and the licence texts are separate later companion material; they
must not be inserted into, substituted for, or described as part of the
original worker ZIP.

## Separate component terms

The archive combines original engineering observations, original native
function serializations, and reference-derived annotation/results. It has no
single blanket licence. Project-authored companion metadata follows
Apache-2.0; that declaration does not relicense upstream code or data.

### missMethyl 1.44.0

The five `native-function-` files for `getMappedEntrezIDs`,
`getFlatAnnotation`, `estimatePWF`, `gometh` and `gsameth` retain
the package's **GPL-2.0-only** declaration.

Package authors: **Belinda Phipson and Jovana Maksimovic**.
The original function sources additionally credit Gordon Smyth for the
probability-weighting smoother and Andrew Y.F. Li Yim for EPIC functionality.
The flattening function credits Jovana Maksimovic and its derivation from
Belinda Phipson's earlier flattening code. The JSON preserves function-specific
attributions.

The source is
[bioc/missMethyl at 3ca88f7dada1aece92cf3f9776eaf50ac010471e](https://github.com/bioc/missMethyl/tree/3ca88f7dada1aece92cf3f9776eaf50ac010471e),
including `R/gometh.R`, `R/gsameth.R`,
`R/getMappedEntrezIDs.R` and `DESCRIPTION`. Exact Git blob identities
are recorded in the JSON. The full applicable text is
[GPL-2.0-only.txt](../../../LICENSES/GPL-2.0-only.txt).

### limma 3.66.0

The original `native-function-tricubeMovingAverage.R` retains
**GPL-2.0-or-later**, as declared by limma. Its authors are
**Gordon Smyth and Yifang Hu**.

The source is
[bioc/limma at 1c4b97114f1fd662b4a4b609cba4ebab72654822](https://github.com/bioc/limma/tree/1c4b97114f1fd662b4a4b609cba4ebab72654822),
`R/tricubeMovingAverage.R`, Git blob
`3b4b660ba776d3e487982e5400f208f6f27fce54`.
The full version-2 text is
[GPL-2.0-or-later.txt](../../../LICENSES/GPL-2.0-or-later.txt);
the original package declaration retains its later-version option.
The Rust adaptation's version-2-only choice does not change this original
upstream function's declaration.

### BiasedUrn 2.0.12

The original `native-function-pWNCHypergeo.R` and
`native-function-dWNCHypergeo.R` retain **GPL-3.0-only**.
The author is **Agner Fog**. The
[official CRAN declaration](https://cran.r-project.org/web/packages/BiasedUrn/index.html)
identifies version 2.0.12 and GPL-3.

The exact source mirror is
[cran/BiasedUrn at b660e2133f612cd5583a4797abfd87c83a8367a4](https://github.com/cran/BiasedUrn/tree/b660e2133f612cd5583a4797abfd87c83a8367a4),
`R/urn1.R`, Git blob
`6a7d0ca2b14f3b7d5de8c8468634e5f81ef23a06`.
The full text is
[GPL-3.0-only.txt](../../../LICENSES/GPL-3.0-only.txt). It is an exact copy
of the repository's existing GPL version-3 legal text, under a filename
matching this component's declaration; no later-version option is added.

These two native R wrappers remain separately attributed source artifacts.
They are not Rust crate source, a new FFI implementation or a combined-programme
licence declaration. The existing meth-enrichment crate notice and its
licence boundary remain unchanged. The independent preservation review must
assess the complete archival distribution without inferring a licence for
linked software from this companion.

### Annotation and database packages

The original worker recorded these versions; the separately reviewed source
declarations identify the terms below.

| Package | Version | Declared terms |
| --- | --- | --- |
| minfi | 1.56.0 | Artistic-2.0 |
| IlluminaHumanMethylation450kanno.ilmn12.hg19 | 0.6.1 | Artistic-2.0 |
| GO.db | 3.22.0 | Artistic-2.0 |
| org.Hs.eg.db | 3.22.0 | Artistic-2.0 |

The full text is [Artistic-2.0.txt](../../../LICENSES/Artistic-2.0.txt).

The 450K annotation package credits **Kasper Daniel Hansen**. Its documentation
identifies Illumina version-1.2 annotation/manifest inputs and author-produced
annotation additions. The subset and derived mapping files retain that
provenance. This package declaration is not a grant over arbitrary raw vendor
material. Exact installed DESCRIPTION bytes and the native data inventory
are pending later hosted receiving.

minfi credits **Kasper Daniel Hansen, Martin Aryee and Rafael A. Irizarry**,
with the contributors identified by its original DESCRIPTION. The
Bioconductor 3.22 GO.db and org.Hs.eg.db declarations credit **Marc Carlson**.
Their source/package URLs, versions and expected installed metadata files are
recorded in the JSON. Package wrapper/assembly declarations do not replace
the notices applicable to underlying GO or other source data.

The RDS contains reference annotation for the present rows of the existing
4,000-name technical CpG universe. It is not a patient assay or an invented
annotation dataset. It was produced using `minfi::getAnnotation`, subset in
the original requested order, then serialized with `saveRDS(..., version=3)`.
The related CpG, gene and alias TSVs retain the native mapping and weighting
operations described in the JSON. The original RDS filename and bytes are
preserved. It is an archival data object, not an installable replacement
annotation package.

### Gene Ontology

GO identifiers, memberships and reference-derived outputs retain
**CC BY 4.0** attribution to the **Gene Ontology Consortium and its annotation
contributors**. Their copyright remains with the relevant creators.
See the [GO source and citation policy](https://geneontology.org/docs/go-citation-policy/)
and [CC BY 4.0 legal text](../../../LICENSES/CC-BY-4.0.txt), including its
warranty disclaimer. This companion gives no warranty of data accuracy,
completeness or fitness.

The original worker used GO.db 3.22.0 and org.Hs.eg.db 3.22.0.
Its archive did **not** retain the native database source-date tables or full
SQLite hashes. The original upstream GO release date and identifier therefore
remain unknown in this companion. A package version is not an upstream GO
release date. The exact original exported GO members are bound by their hashes.

The original `.getGO` path obtained membership through
`org.Hs.egGO2ALLEGS`, deduplicated gene/GO pairs, and queried GO.db metadata.
The original set-membership and set-index exports retain all source sets,
including those with no genes in the tested universe; eligibility is recorded
as a separate disposition. GO rows remain distinguished from Reactome rows by
their original collection identity. Full-family numerical diagnostics remain
the original observations, including their discrepancies.

### Reactome release 98

The source is the original
[NCBI2Reactome_All_Levels.txt identifier-annotation file](https://download.reactome.org/98/NCBI2Reactome_All_Levels.txt),
97,248,132 bytes, SHA256
`272ca73c16eb285be1698e07c81912335a1d3804e125f789f5160dff150be243`.
The [release-98 announcement](https://reactome.org/about/news/299-version-98-released)
assigns **CC0-1.0** to annotation files and derived interaction data.
The primary [Zenodo version-v98 record](https://zenodo.org/records/24067822),
Reactome Download Directory, identifies release DOI
[10.5281/zenodo.24067822](https://doi.org/10.5281/zenodo.24067822).
This is a release-level citation; the identifier file is bound independently
by its URL, size and SHA256 above. The directory archive was not downloaded.
The full text is [CC0-1.0.txt](../../../LICENSES/CC0-1.0.txt).

Credit is retained to Reactome and its collaborating institutions:
Ontario Institute for Cancer Research, Oregon Health and Science University,
New York University Langone Medical Center, and EMBL-European Bioinformatics
Institute. The original transformation selected Homo sapiens, positive numeric
gene identifiers and unique gene-pathway pairs, with the predeclared exclusions
and counts recorded in the JSON. The original evidence spans all hierarchy
levels and both IEA/TAS categories.

This declaration concerns identifier-annotation data. No Reactome software
occurs among the eight R function files. This companion makes no assertion
about modern versus historical Reactome software licences and does not extend
the annotation-data declaration to code, database dumps, illustrations or
branding.

## Mechanical changes and complete coverage

The original worker serialized installed R functions using
`deparse(function, control="all")` and `writeLines(..., useBytes=TRUE)`.
Those serializations are not byte-for-byte copies of the upstream source
files; function names, original source paths, authored attributions and terms
are supplied separately here. No function is renamed, removed or rewritten
inside the original ZIP.

The complete original inventory is classified as follows:

| Group | Members |
| --- | ---: |
| missMethyl original function serializations | 5 |
| limma original function serialization | 1 |
| BiasedUrn original function serializations | 2 |
| Annotation RDS and mapping tables | 5 |
| GO-specific outputs | 4 |
| Reactome-specific outputs | 5 |
| Mixed-family tables and diagnostics | 7 |
| Independent invented native test grids | 2 |
| Other run/profile/provenance observations | 106 |
| **Total** | **137** |

Each member has its own entry in the JSON. A component listed as a method or
provenance reference does not imply that the component's code is copied into
that member. Conversely, grouping run observations together does not label
reference-derived contents as invented data. Mixed files retain every
applicable source component.

## Later evidence and historical limits

The pending hosted exporter adds seven original installed DESCRIPTION copies,
two AnnotationDbi metadata tables and one size/SHA256 inventory: ten new files.
The companion separately receives two existing boundary files, metadata.tsv
and sha256sums.txt, for twelve embedded closure records in total. The exporter
copies no new annotation or SQLite payload. The filenames and empty receiving
slots are explicit in the JSON. Each raw UTF-8 slot, when populated, must
reproduce the complete received file bytes and match its size/SHA256.

Ready preservation requires a successful main-push producer. The provider
head, actual checkout and received source revision must be separately recorded
and equal. The exporter SHA256 must match both the current tracked
scripts/tests/meth_enrichment_reference.R and generator_sha256 in the preserved
metadata.tsv. The preserved sha256sums.txt must bind metadata.tsv, all ten
new metadata files and all 23 compared exports. The R source is a tracked
dependency; the published companion sidecar set remains nine files. PR
evidence may be recorded while held, including differing provider/checkout
revisions, without satisfying this main-push readiness condition.

The pending comparison covers 23 original function, annotation, membership,
native result and test-grid members. Any match establishes only that the later
observed pinned-package installation produced those same exported bytes.
It does not establish the original worker's unrecorded full SQLite hashes or
actual original source dates. Later metadata belongs to its later source
revision/run/artifact and must remain in that separate namespace.

Historical reproducibility and preservation/licence sufficiency are different
questions. This companion leaves both the historical gaps and the pending
source-specific preservation decision visible. It neither invents missing
history nor treats an unrecorded historical date as an automatic legal
prohibition.

## Licence text provenance and receiving boundary

The JSON pins all seven full licence-text files by SHA256 and size. Existing
Apache and GPL version-2 texts are reused unchanged. The GPL version-3-only
file copies the existing GPL-v3 text byte-for-byte. The Artistic, CC BY and CC0
texts are exact files from the official SPDX licence-list-data snapshot
`8ef412df51e71cd92dafdf837676973375627222`, with the issuing organisations'
legal-text URLs recorded alongside them. The source declarations determine
each component's terms; a text filename does not change an upstream grant.

A future publisher must preserve the original ZIP unchanged and bind the
separate companion and required licence texts in its complete immutable
readback. This companion update is for atomic integration with dormant
rv_p1_reference_v1 support and its tests in the existing publisher. Its
implemented flag describes that combined candidate. The active publication
plan remains unchanged; all publication/review eligibility flags remain false.
All scientific, sample, performance and production-default admission flags
remain false. Licence/source preservation does not resolve numerical
discrepancies or qualify a production method.
