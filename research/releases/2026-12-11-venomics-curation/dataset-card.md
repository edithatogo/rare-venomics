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
- venomics
- envenomation
- host-response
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

The 11 December 2026 metadata reconciliation covers **34 registered releases**
and **286 declared object entries**. Entries may repeat the same paths across
historical notice releases. There are **273 distinct current payload paths**;
none of these counts represents independent people or cohorts.
The existing read-only publisher inventory verified every registered release
against its exact selected Hub revision. Current releases use revision
`872983372a3a7d3f3d63df5f6c97c3832623ecc5`; historical reuse releases retain their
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
| `2026-12-11-t06-response-originals` | 15 | 13,891,917 |
| `2026-12-11-v01-public-sources` | 15 | 3,046,414 |
| `2026-12-11-v02-animal-originals` | 34 | 916,024,697 |
| `2026-12-11-venomics-notices` | 2 | 18,115 |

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

## 11 December 2026 — independent venomics sources

V01 clinical/aggregate, V02 animal and T06 host-response streams have
independent research routes and explicit shared linkage. Original source
preservation does not admit scientific inference.

- **`2026-12-11-v01-public-sources`**: Selected source scope: Corrected
  author-deidentified North-West China v2.0 release and original AVIP JATS
  published tables.
- **`2026-12-11-v02-animal-originals`**: Selected source scope: Morbakka and
  Alatina genomes, Alatina transcriptome/supporting data, Bothrops paired source
  tables and Chironex measured-venom supplements.
- **`2026-12-11-t06-response-originals`**: Selected source scope: Four
  additional GEO host-response studies: GSE248215, GSE334138, GSE287744 and
  GSE92866.

Exact identities, attribution and limits are in each release NOTICE and
manifest. The public clinical files were independently reviewed at their exact
source version; this is not permission to publish private clinical records or
unrestricted EHR narratives. The corrected116-patient release overlaps the
original68-patient dataset. Shifted dates, animal species and treatment
comparisons retain source limitations. GenBank/GEO objects retain NCBI
contributor-rights qualifications; no universal CC0 licence applies. Article
supplements retain their source-specific CC BY4.0/CC0 terms as documented.

### LOINC notice for the clinical laboratory catalogue

This material contains content from LOINC (<http://loinc.org>). LOINC is
copyright © Regenstrief Institute, Inc. and the Logical Observation Identifiers
Names and Codes (LOINC) Committee and is available at no cost under the license
at <http://loinc.org/license>. LOINC® is a registered United States trademark of
Regenstrief Institute, Inc.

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

[licences]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/6a06925be55689c2f6e4992dfc2975b851f617ad/LICENSES.md

## 11 December 2026 — first reviewed venomics results

The selected independent clinical, animal and host-response analyses have
actually run. The complete [results and N2 report][venomics-results],
[figure][venomics-figure], [execution receipt][venomics-execution] and
[source-specific reuse notice][venomics-notice] accompany the full result
families under `gold/venomics/2026-12-11-first-results/`.

- **V01 clinical:** 116 source-reported patients, with repeated measurements
  reduced to relative-admission windows. Among 108 evaluable in both windows,
  23 acquire additional recorded coagulation flags over their full admission.
  This is cumulative ascertainment, with observation and testing limitations.
- **V01 Australian aggregate:** AIHW and AVIP retain their separate published
  administrative definitions, suppression and incompatible denominators.
- **V02 animal:** 14 individual culprit snakes, technical duplicates aggregated,
  two spectral representations and all prespecified composition summaries.
- **Joint V01/V02:** the same 14 linked cases, 13 prespecified comparisons and
  all omission sensitivities. None meets the Holm-adjusted threshold. The
  ambiguous captive Control remains excluded.
- **T06 host response:** four reported donor contexts and 24 deposited assays,
  with all 15,557 eligible features across four comparisons (62,228 rows) and
  all 38,269 exclusions retained. Donor heterogeneity and omission sensitivity
  are descriptive; unknown culture and batch allocations remain unresolved.

These are bounded secondary analyses, not independent biological validation,
causal treatment estimates, inherited-susceptibility results or a claim that
all proposed sources are ready. The streams retain their own biological units
and explicit linkage rules. Patient- or donor-labelled derived tables are not
included. CSV gzip transport is lossless and separately hash-bound to the
unchanged executed files. The dated assurance inventory above remains its
historical snapshot; this addition does not update that Croissant inventory.

All previous source notices and the `license: other` designation remain in
force. The reviewed result manifest supplies exact object identities; an
immutable publisher readback establishes actual publication.

[venomics-results]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-first-results/N2.md
[venomics-figure]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/resolve/main/releases/2026-12-11-venomics-first-results/figures/summary.png
[venomics-execution]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-first-results/execution.json
[venomics-notice]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-first-results/NOTICE.md


## Additional venomics source curation — 11 December 2026

The `2026-12-11-venomics-curation` release preserves 91 additional static
originals (408,300,158 bytes), plus versioned metadata, open article evidence,
a small GenBank snapshot and source-quality projections. The static originals
are 30 PXD043541 Comet search outputs and its checksum manifest, 59 GSE92866
CEL arrays, and the GSE248215 Biomolecules article supplement ZIP.

The clinical V01, animal V02 and host-response T06 streams remain independent.
The original 116-patient cohort and the 14-pair Bothrops pilot retain their
frozen definitions. Five additional reference snakes are not five additional
clinical pairs, and their search files do not replace missing abundance tables.
Eight mitochondrial chromosome records from an additional Morbakka source
represent one reported DNA-animal context, with unresolved specimen/date/version
conflicts. No new functional or phylogenetic claim is made from preservation.

The eAtlas source-quality projection is aggregate only; historical and expanded
releases overlap and cannot be summed. Original event narratives, exact
individual dates and locations are not included. The Australian burden addendum
uses source-specific hospitalisation-case definitions and retains differing
published numerators and source-literal code labels. It does not reinterpret
administrative venomous-animal categories as confirmed toxic envenomation.

GSE92866 supports a separately frozen 11-person pre/post immunotherapy
description, subject to exact reviewed source and method gates. Allergy/VIT
response is not natural envenomation or causal treatment efficacy. Results
are published separately only after actual execution and full-family review.

See [source curation](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-curation/qualification/README.md),
[manifest](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-curation/manifest.json) and
[source-specific NOTICE](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/main/releases/2026-12-11-venomics-curation/NOTICE.md).
The full supplied eAtlas metadata and mandatory attribution/disclaimer must
accompany derivative products. NCBI distribution policy retains submitter rights;
PRIDE CC0 and individual article licences apply only to their stated objects.
No blanket relicensing applies, and the dataset card retains `license: other`.
