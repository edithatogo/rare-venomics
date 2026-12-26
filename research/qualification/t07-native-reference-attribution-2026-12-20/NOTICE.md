# Native reference archive attribution companion

## State and exact original

This is a source-attribution companion for the unchanged original P1 archive.
Later hosted source metadata and all 23 exported-byte comparisons were received
and independently verified on 27 December 2026. Independent source-specific
review accepted the unchanged original archive with this separate companion.
`reviewed_for_publication`, `redistribution_qualified` and
`publication_eligible` are true in `archive-companion.json`.
These describe preservation eligibility. Publication requires a separately
approved native plan and the existing publisher gates; `publication_performed`
remains false. This contribution records no durable-retention claim.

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

The 450K annotation package credits **Kasper Daniel Hansen** and declares
**Artistic-2.0**. Its
[annotation manual](https://bioconductor.org/packages/release/data/annotation/manuals/IlluminaHumanMethylation450kanno.ilmn12.hg19/man/IlluminaHumanMethylation450kanno.ilmn12.hg19.pdf)
identifies Illumina's `HumanMethylation450_15017482_v.1.2.csv` annotation/manifest
as the principal input, together with author-generated SNP-overlap annotations
derived from **NCBI dbSNP through UCSC Common SNP tables**. Attribution is
retained to Illumina, the package author, the UCSC Genome Browser Group,
NCBI/dbSNP and the contributing data producers.

The [Illumina v1.2 column guide](https://knowledge.illumina.com/microarray/general/microarray-general-reference_material-list/000001567)
identifies additional provenance within the packaged annotation: UCSC gene and
island annotations, FANTOM4 promoter classifications, ENCODE enhancer/regulatory/
DNase annotations, Methylation Consortium classifications and HapMap-derived
forward sequence. These acknowledge the origins documented for packaged
annotation fields; they do not claim that complete upstream databases were
copied or independently obtained by this exporter.

The original exporter called `minfi::getAnnotation` with its defaults and
selected rows only. The
[version-pinned minfi implementation](https://github.com/bioconductor-source/minfi/blob/e6780b44c4c4ab38bee5f31d43c87513820059b1/R/IlluminaMethylationAnnotation-class.R)
combines the annotation object's default tables, rather than every available
table. All returned columns remain in the saved subset. The package documents
its normalization of empty island classifications to `OpenSea`.

The exact installed DESCRIPTION bytes and native data inventory from the later
successful main producer are embedded in the JSON, with their byte sizes and
SHA256 values. They establish the later package declaration and version.
The exact 0.6.1 default-group/ordered-column recipe was not separately retained.
The inspected
[maintainer creation recipe](https://github.com/hansenlab/IlluminaHumanMethylation450kanno.ilmn12.hg19/blob/fdb02793ead13bf822909dd865662697368d469f/inst/scripts/createAnno.R)
declares 0.6.0; it explains source structure but cannot replace installed 0.6.1's
identity. The original and later RDS bytes match without reconstructing the
historical upstream source dates or that recipe.

Source-use information is linked from [UCSC](https://genome.ucsc.edu/license/),
[NCBI](https://www.ncbi.nlm.nih.gov/home/about/policies/),
[ENCODE](https://genome.ucsc.edu/ENCODE/terms.html) and
[FANTOM4](https://fantom3.gsc.riken.jp/4/download/).
UCSC permits broad data reuse while preserving external-provider restrictions
and requesting credit. NCBI imposes no restriction of its own on molecular-data
distribution, but does not warrant third-party rights, accuracy or completeness.
ENCODE requests source acknowledgement and citation. FANTOM4 requests citations
to its resource and relevant papers; no FANTOM5/6 licence is substituted.
These qualifications remain applicable. The package's affirmative declaration
does not grant rights over unrelated raw vendor material or upstream databases.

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
`deparse(function, control="all")` and `writeLines(..., useBytes=TRUE)` during
run 50502417613 at source `54cb5d777e10d3448d691fe15fff978f0874abef`.
The provider records artifact creation at 2026-12-19 15:28:03 UTC; this
identifies the original extraction event without inventing an exact per-function
timestamp.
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

On 27 December 2026, bounded in-memory receiving verified the complete original
ZIP and all 137 member sizes, CRC32 values and SHA256 values against the existing
inventory. The original 16 MiB ZIP, 80 MiB expanded and 56 MiB member limits
remain unchanged.

The separate later source is successful main-push
[run 50599410143](https://github.com/edithatogo/rare-venomics/actions/runs/50599410143),
attempt 1, source `d8677ac367e10e359c8a64f4a0078760747292ce`, artifact
**17356686936**. Its complete ZIP is 11,080,139 bytes, SHA256
`0782849fc56f773e3dee89853a1ff18d57a40b53f70ca48c0c7f882f40f7d159`.
Provider head, retained checkout revision and received source revision agree.
The actual producer workflow and exporter Git blobs are recorded in the JSON.

The companion receives seven original installed DESCRIPTION copies, two
AnnotationDbi metadata tables and one installed-input size/SHA256 inventory.
Two boundary files, `metadata.tsv` and `sha256sums.txt`, make twelve complete
raw UTF-8 records. Every record reproduces the received bytes without newline
normalization and has a verified size/SHA256. The received manifest binds all
38 listed source outputs, including the metadata and all 23 compared exports.
The original and later `packages.tsv` bytes agree, and all seven received
package version/licence declarations match the existing component declarations.

The later exporter SHA256 is
`b2bd78a79c40f67c871f98959b793129c2a87cd4f57cbd872d0a2cda386ca389`.
It agrees with the tracked exporter at the producer revision, the unchanged
exporter at receiving base `4d112ab5495779fd88fc3541e9d4f30688ae5345`,
and `generator_sha256` in the received metadata. The original exporter remains
separately pinned to its original revision and hash.

The whole later archive has 153 members and 90,862,637 expanded bytes.
Receiving streamed its 44 native-reference folder members and one checkout
record: 45 members, 64,464,436 expanded bytes. Unrelated later members remain
bound by the whole-ZIP hash; they were not individually decompressed or
CRC-checked. The first attempt stopped after applying the original archive's
80 MiB expanded cap to the entire later P1 bundle. The JSON preserves that
inspection-scope mismatch and the successful bounded follow-up. It is not a
failed numerical qualification. No extraction, repository execution, local
repository/dataset retention or publisher invocation occurred.

All 23 original function, annotation, membership, native-result and test-grid
exports have matching byte sizes and SHA256 values. Their exact ordered results
are recorded in the JSON. Reviewer `/root/receive497_evidence` independently
read both archives, compared all 23 exports directly and matched all twelve
embedded raw records to their archive bytes. That review is bound to immutable
evidence commit `c5ab50247f8e4ae94b8a9184518e3a99dc601ae3`.
These matches establish only that the later observed installation produced the
same tested exports. They do not establish the original worker's unrecorded
full SQLite hashes or actual original source dates. Later database metadata and
source dates remain exclusively under the later run/artifact/source namespace.

The annotation source acknowledgements above distinguish package declarations,
documented field origins and the unrecovered exact 0.6.1 default-group/column
recipe. The latter remains a reproducibility limit. The independent source
review found no demonstrated restriction requiring permission from every
database named in the vendor column guide. Reviewer
`/root/native_attribution_review` accepted source-specific preservation against
evidence commit `91754fd523d5a5db54e44aec74a6481718340bc7`.
The separate `/root/t07_next_ready` contract review verified the embedded
identities, manifest, comparison structure and notice pin at that revision.

Historical reproducibility and preservation/licence sufficiency remain
separate questions. Historical nulls are preserved alongside the positive,
bounded preservation-eligibility decision. Missing original dates are not
replaced with later dates and are not themselves an automatic legal prohibition.
The independent review identities and exact evidence revisions are retained
in the JSON; none grants scientific or production admission.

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
readback. The dormant `rv_p1_reference_v1` adapter and its tests are already received in
the existing publisher. This update receives source evidence into its companion;
it does not activate a native publication plan. The active publication
plan remains unchanged. Preservation eligibility is recorded, while actual
publication remains unperformed and requires its own approval and complete
immutable readback.
All scientific, sample, performance and production-default admission flags
remain false. Licence/source preservation does not resolve numerical
discrepancies or qualify a production method.
