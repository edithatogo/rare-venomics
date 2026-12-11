# First venomics results: attribution and reuse

Release: `2026-12-11-venomics-first-results`, 11 December 2026.

These are project-derived aggregate results, complete feature summaries and
review records from the selected, frozen secondary analyses. This release does
not add original clinical records, donor-labelled response tables or labelled
leave-one-out values. Original source objects and their individual notices
remain at [the pinned source revision][originals]. The complete analysis,
definitions, exclusions and limitations are in [N2.md](N2.md).

## Clinical and Australian aggregate sources

The corrected North-West China v2.0 dataset is attributed to Yu Zhang and
colleagues, [Zenodo DOI 10.5281/zenodo.24753265][china], under the source's
CC BY 4.0 terms. The 116-person release includes the earlier 68-person cohort;
the versions are not independent samples. Relative admission timing is used
because dates are shifted within participants. The project supplies new
aggregate ascertainment and completeness calculations, without implying author
endorsement, adjudicated VICC or a treatment-effect estimate.

The selected AIHW 2021–22 tables retain AIHW attribution and the source-specific
reuse conditions recorded in the [AIHW projection notice][aihw]. Suppression
and rate labels are preserved. The logo-bearing workbook is not added to this
result release. AVIP published tables retain their article attribution and
terms in the [V01 source notice][v01-notice]. The derived Australian summaries
are separate administrative-denominator audits, without individual linkage or
reconstruction of suppressed cells.

This material contains content from LOINC (<http://loinc.org>). LOINC is
copyright © Regenstrief Institute, Inc. and the Logical Observation Identifiers
Names and Codes (LOINC) Committee and is available at no cost under the license
at <http://loinc.org/license>. LOINC® is a registered United States trademark of
Regenstrief Institute, Inc.

## Bothrops animal profiles and linked pilot

The original publication and supporting tables are attributed to
Moura-da-Silva and colleagues, [PLOS Neglected Tropical Diseases,
DOI 10.1371/journal.pntd.0008299][bothrops], under CC BY 4.0. This release adds
complete composition summaries and the prespecified exploratory association
and omission analyses. The 14 culprit snakes are the biological units; two
technical runs do not create additional animals. The original study already
reported venom–clinical associations. These results are a benchmark reanalysis,
with the ambiguous captive Control excluded and no independent-validation
claim. The [V02 source notice][v02-notice] retains the original attribution.

## GSE287744 host response

The source deposit is [NCBI GEO GSE287744][geo], associated with
[Biomolecules 2025, DOI 10.3390/biom15030381][response-paper]. NCBI contributor
rights and accession-specific qualifications remain applicable, as recorded in
the [T06 source notice][t06-notice]. Public availability is not represented as
an accession-specific CC0 or CC BY licence.

The derived tables preserve all 15,557 eligible features across four fixed
comparisons and all 38,269 excluded features, with source feature identifiers
and annotations. They contain aggregate descriptive measurements across four
source-reported donor contexts. The fractional measurements, relative-signal
transform, unknown batch allocation and lack of established independent
culture replication remain material limitations. The gzip transport is
lossless; [packaging.json](packaging.json) binds both compressed objects to the
unchanged executed CSV hashes.

## Project material and release identity

Original project documentation, plots, code and review records are supplied
with their provenance. The project's software licence does not relicense any
source dataset. The Hub card retains `license: other` and the existing
[source-specific licensing register][licences]. No blanket licence is asserted
over this mixed collection. Reusers must retain the relevant source notices
and attribution alongside selected objects.

The publisher's legacy `source_repository` manifest field is retained to
satisfy its established contract. Actual analysis code and execution are bound
to `edithatogo/rare-venomics`, revision
`17750903c36273f475dd6110828d04b346dcd98e`, in [execution.json](execution.json).
The immutable pre-execution protocol anchor is
`ffc248ac7bd32b1d33c54a4e9ee85fe1ad3738d3`.

Preparing this manifest does not establish publication. The existing trusted
publisher must verify the actual uploaded objects at an immutable Hub revision.
The new root card can replace only the exact, previously verified 10,010-byte
card with SHA-256
`289f3c6272a3527f2cfc044233139aacf214e8da86b4b110ae61278020d467c2`.

[originals]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5d6bc611a16e39b061c670f60611a05a3b187afe
[china]: https://doi.org/10.5281/zenodo.24753265
[aihw]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/c0c1c8816aa0f101a3cc147c472592c884ad8210/releases/2026-12-10-v01-aihw-animals/NOTICE.md
[v01-notice]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/5d6bc611a16e39b061c670f60611a05a3b187afe/releases/2026-12-11-v01-public-sources/NOTICE.md
[bothrops]: https://doi.org/10.1371/journal.pntd.0008299
[v02-notice]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/5d6bc611a16e39b061c670f60611a05a3b187afe/releases/2026-12-11-v02-animal-originals/NOTICE.md
[geo]: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE287744
[response-paper]: https://doi.org/10.3390/biom15030381
[t06-notice]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/5d6bc611a16e39b061c670f60611a05a3b187afe/releases/2026-12-11-t06-response-originals/NOTICE.md
[licences]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/6a06925be55689c2f6e4992dfc2975b851f617ad/LICENSES.md
