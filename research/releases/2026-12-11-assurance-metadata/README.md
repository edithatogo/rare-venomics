---
pretty_name: Rare Omics Atlas — source datasets and experiment evidence
license: other
license_name: rare-omics-source-specific
license_link: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/LICENSES.md
tags:
- methylation
- rare-disease
- genomics
- metadata
- provenance
language:
- en
viewer: false
---

# Rare Omics Atlas

This dataset preserves source-bound public data and research engineering
evidence for [Rare Venomics](https://github.com/edithatogo/rare-venomics).
Use immutable Hub revisions and the selected release's exact manifest and
provenance. Original project code is Apache-2.0; data and third-party rights
remain source-specific in [LICENSES.md][licences]. The Viewer remains
intentionally disabled for this heterogeneous collection of source archives.

## Received release inventory

The 11 December 2026 metadata reconciliation covers **30 registered releases**
and **220 declared object entries**. Entries may repeat the same paths across
historical notice releases; they are not 220 distinct files or people.
The existing read-only publisher inventory verified every registered release
against its exact selected Hub revision. Current releases use revision
`c6087dabbe1b82aa214d73f6dab1fb4985c90521`; historical reuse releases retain their
own immutable revisions. Ordinary small objects were downloaded and hashed;
large objects used size and LFS SHA-256 metadata, without a new full download.

[Machine-readable inventory][inventory] records each manifest identity, source
commit, selected Hub revision, entry count and declared size. The
[Croissant 1.1 projection][croissant] describes only those release metadata
records. It includes no assay table, patient record, raw archive loader or
scientific admission. BioCroissant's inspected upstream schema and validator
remain a skeleton, so this release makes no BioCroissant conformance claim.

| Release | Entries | Declared bytes |
| --- | ---: | ---: |
| `2026-11-22-metadata-subset` | 13 | 2,291,274 |
| `2026-11-25-v01` | 4 | 6,018 |
| `2026-12-08-acquisition-notices` | 3 | 13,338 |
| `2026-12-08-catalogue-refresh` | 7 | 2,197,298 |
| `2026-12-08-cellosaurus-reference` | 2 | 55,103 |
| `2026-12-08-cpic-change-history` | 3 | 101,339 |
| `2026-12-08-cpic-diplotypes` | 16 | 2,211,630 |
| `2026-12-08-geo-originals` | 4 | 3,828,983,028 |
| `2026-12-08-lysosomal-additional` | 6 | 24,219,719 |
| `2026-12-08-lysosomal-engineered` | 14 | 77,215,328 |
| `2026-12-08-methylation-matrices-wave2` | 13 | 544,964,002 |
| `2026-12-08-methylation-originals-wave1` | 4 | 3,880,496,758 |
| `2026-12-08-methylation-reference-leads` | 6 | 174,633 |
| `2026-12-08-pipeline-notices` | 3 | 10,419 |
| `2026-12-08-plos-supplements` | 3 | 1,187,211 |
| `2026-12-08-reconciliation-notices` | 3 | 16,343 |
| `2026-12-08-skin-supplement` | 2 | 1,284,040 |
| `2026-12-08-t07-synthetic` | 30 | 34,134 |
| `2026-12-08-venomseq-originals` | 3 | 3,629,636 |
| `2026-12-09-methylation-originals-wave3` | 6 | 3,346,966,093 |
| `2026-12-09-methylation-originals-wave4` | 11 | 3,471,287,999 |
| `2026-12-09-native-method-diagnostics` | 20 | 225,452 |
| `2026-12-10-kabuki-neural-chip-original` | 2 | 13,139,378,206 |
| `2026-12-10-methylation-matrices-wave7` | 4 | 5,812,711,038 |
| `2026-12-10-methylation-originals-wave5` | 3 | 4,478,500,640 |
| `2026-12-10-methylation-originals-wave6` | 3 | 5,923,272,044 |
| `2026-12-10-methylation-processed-originals` | 16 | 3,405,007,412 |
| `2026-12-10-rare-disease-array-chromatin-originals` | 5 | 1,871,195,466 |
| `2026-12-10-rare-disease-processed-originals` | 8 | 19,498,529 |
| `2026-12-10-v01-aihw-animals` | 3 | 60,790 |

Input manifests and provenance live under `releases/<release_id>/`, except the
original metadata-only staging record whose exact source is retained in the
inventory. Historical notices and releases remain available at their original
revisions. This reconciliation adds metadata and updates the current card;
it does not replace original source objects or execution receipts.

## Public catalogue and count units

The historical November catalogue at `silver/catalogue/2026-11-22/` contains
29 accessions, 2,532 series–assay memberships, 2,465 distinct GEO assay accessions
and 4,514 source-declared file records. Its refreshed 29-accession snapshot at
`silver/catalogue/2026-12-08/` remains preserved.

The separately received expanded snapshot at
`silver/catalogue/2026-12-08-expanded/` contains **35 accessions**,
**3,605 series–assay memberships**, **3,538 distinct assay accessions** and
**5,535 source-declared file records**. Its 138 source requests completed with
zero failed accessions. These counts come from its exact retained summary;
SuperSeries/subseries can repeat assays, and catalogue membership is not an
independent participant, cohort or scientific-admission count.

The catalogue describes source-declared files. Registered releases select
particular original files and metadata under their own permissions and checks;
they do not imply every file from every provider has been mirrored. The
remaining source dispositions, including the rights hold for PXD003403, remain
in the [source disposition register][dispositions].

## Engineering and scientific evidence

The existing engineering output graph publishes complete outcomes, run evidence,
interpretation and reports under `gold/experiments/`. Input content, reviewed
code, plan and gates determine each analysis identity. A published output does
not trigger another analysis of itself.

The received first Kabuki CpG benchmark and its scientific limitations are
reported in the [source-bound completion report][kabuki]. Its 40 selected assays
and private per-probe numerical exports have their separate QC, admission,
protocol and evidence boundaries; this metadata release does not publish them.
The selected R route's acceptance does not qualify the held Rust numerical
candidate or regional, pathway, classifier or clinical inference.

## Use, rights and security limits

Use the official Hub client with an immutable revision and verify the selected
manifest and hashes. Transfer integrity, malware scanning, numerical method
qualification and scientific acceptance are separate observations. Source
licences and notices remain attached; CPIC terms do not relicense GEO, article
supplements or clinical-event records.

The Hub's documented antivirus coverage is limited to files smaller than 2 GB.
A missing or queued scan is not a clean scan. Several registered originals are
larger; selected archive checks do not establish whole-collection malware
clearance. Do not execute archive contents or deserialize untrusted models.
The repository's current model tooling verifies pinned input identities and
scores offline outputs; it does not supply an admitted model loader or clinical
model. Safetensors naming alone is not evidence of numerical or clinical safety.

Raw API responses with contacts, controlled companion data and unrestricted
patient narratives remain outside the reviewed public projections. Clinical
event and animal-specimen admission require their own evidence. The owner's
current institutional determination remains separate from source-specific
rights, biological independence, QC and each analysis protocol.

[inventory]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/metadata/assurance/2026-12-11/release-inventory.json
[croissant]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/metadata/assurance/2026-12-11/croissant.json
[dispositions]: https://github.com/edithatogo/rare-venomics/blob/main/research/experiments/source-dispositions.json
[kabuki]: https://github.com/edithatogo/rare-venomics/blob/main/research/qualification/kabuki-cpg-completion-2026-12-10.md

[licences]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/c6087dabbe1b82aa214d73f6dab1fb4985c90521/LICENSES.md
