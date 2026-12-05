# Bounded source discovery receipt — 2026-12-05

Scope: T01.01b / T08, PR #103. Owner states approval for dataset qualification in the 2026-12-05 instruction; formal institutional approval identifier and approved transfer/storage conditions not supplied here. Repository and dataset terms remain independently binding. No human-level data or molecular bytes retrieved on public hosted infrastructure.

## Executed evidence

[Hosted run 47483477817](https://github.com/edithatogo/rare-venomics/actions/runs/47483477817), revision `eee5cdb6a20e9e40aea274e952d7f4e6910c567f`, artifact 15917805008, locally inspected. ZIP SHA256 `6d4b424a2e40a066e3962e7b8e9507e0e60b85ad13ebf0223742e2714f7b3b32`; receipt JSON SHA256 `af8862f66ce8c8656c8e052a26d73d58ce1f23d32dad347c689f2261527d54bc`. Seed SHA256 `027ef7a79e5ef81e0e21938ad66b3fc425096103239471516410856c542bdcf1`; native-query manifest SHA256 `36a5ca61b76e3d69ee795c4c80c42a60876ed6e0967eb53dd2b3ae89f6e2e34d`.

25/25 project file declarations verified. 16 GEO projects had 32 declaration rows (not a deduplicated file count). Ordinary research reuse has a positive GEO repository basis, but each source's specific terms must be checked. PRIDE has 256 files with size declarations and 83 source checksum declarations; individual licences remain unknown in the receipt.

| PRIDE | Files | Source checksums |
| --- | ---: | ---: |
| PXD007081 | 10 | 9 |
| PXD052082 | 101 | 0 |
| PXD032191 | 13 | 13 |
| PXD060270 | 22 | 0 |
| PXD049336 | 48 | 0 |
| PXD029618 | 62 | 61 |

Zenodo records 14827155 (25 files), 13905094 (34 files), 17296003 (24 files): explicit CC BY 4.0 declaration and checksum for every listed file. These are verified source declarations, not independently verified byte checksums, clinical admission, or permission to redistribute human-level data.

## Discovery

31/32 source-native queries succeeded; none of the successful queries hit the configured cap. GEO: 9/10, 92 record-query memberships, 90 distinct IDs. OmicsDI: 22/22, 122 memberships, 109 distinct source-qualified IDs (88 ArrayExpress, 16 BioStudies literature, one each MetaboLights, PRIDE, GEO, BioProject and EGA). The geo-MPS request returned HTTP 200 but failed validation with ValueError; its result count remains unknown, not zero. The overall job exited 2 as designed and was not a clean pass. Retain this failed receipt.

Screening is incomplete: GSE124283 expression rather than methylation; GSE293586 mouse; GSE53740 tauopathy. S-EPMC9519376 is literature for the Shen Fabry study, not an independent methylome. GSE330325 / PRJNA1463641 is a candidate non-LSD GSD Ia fibroblast EPIC v2 comparator. Two primary human Fabry methylation studies remain author-request candidates, not admitted data. Source-native disease groups are a bounded first search, not an exhaustive systematic review.

## Gates

Strict CI on the candidate flagged lint, format, type and patch coverage failures. Do not merge or mark the track complete without resolving them and re-running native/hosted gates. Next: repair failed MPS query, screen distinct candidates against modality, human species, disease and data availability, resolve source-specific rights and approved acquisition environment, acquire permitted files and verify actual bytes, record immutable manifests and assess assay/donor independence. Searchright #853 is the candidate shared OmicsDI adapter; do not claim its live qualification from this direct source run.
