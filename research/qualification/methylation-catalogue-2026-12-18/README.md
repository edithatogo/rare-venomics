# Methylation catalogue reconciliation — 18 December 2026

The six primary methylation accessions have **10 preserved measurement
objects**. The wider bounded inventory has **20 objects across 11 accessions**;
each selected file is present at the same immutable Hub revision with matching
LFS SHA-256 and byte count. No approved missing object requires copying.

ADNP is the material exception in interpretation: its measurement is a
signal-intensity matrix. `GSE152427_RAW.tar` contains only a platform reference,
with **zero IDAT files**, and remains held from measurement intake.

This is a catalogue and file-identity review. It does not newly admit cohorts,
resolve participant pairing, qualify preprocessing or repeat the scientific
benchmark. The original source registers and published manifests remain intact.

## Evidence and scope

- Reviewed Git base: `9a413a35018c212f81311da93100ec1ed6fc70bf`.
- [Immutable Hub snapshot][hub]:
  `4cdaf92ff3c20d8e1145cb48c9a365aba1511623`, public and ungated when checked.
- [Complete machine-readable reconciliation](reconciliation.json), including
  each source URL, release/source revision, checksum, rights and disposition.
- [Frozen observations](hub-observation.json): 18 complete manifest/provenance
  text reads; complete accession directory listings; independent public API
  LFS metadata; the immutable 35-accession catalogue and selected series files.
- [Validation](validation.json): actual focused checks and their limits.

All selected release manifests match their existing repository copies byte for
byte; their provenance hashes match. The expanded dataset catalogue was read
and verified against its release SHA-256. The complete 1,335,599-byte declared
file catalogue was also read back and hashed before projecting the 21 relevant
series-level file declarations. Individual IDAT URLs describe archive members
and are not separate duplicate-copy requests.

Large molecular files were **not downloaded again**. Their verification tier is
immutable LFS metadata SHA-256 and size, compared with the reviewed manifest.
This is distinct from a fresh full-file checksum readback. The historical
full-source and publisher receipts retain their original scopes.

## Primary methylation sources

These six sources measured DNA methylation using arrays.

| Cohort | Accession | Platform | Present files |
| --- | --- | --- | --- |
| Kabuki/CHARGE | GSE97362 | HM450 | Raw IDAT archive |
| Kabuki | GSE116300 | HM450 | Raw IDAT; M and beta matrices |
| Kabuki | GSE218186 | EPIC | Raw IDAT; beta/detection matrix |
| Sotos/Weaver | GSE74432 | HM450 | Raw IDAT archive |
| Sotos | GSE191276 | EPIC | Raw IDAT; signal matrix |
| ADNP candidate | GSE152427 | EPIC | Signal-intensity matrix |

- **GSE97362:** Selected Kabuki subset only.
- **GSE116300:** Molecular/control provenance remains subset-specific.
- **GSE218186:** Public IC1; no IC2 raw release inferred.
- **GSE74432:** Mixed tissue/diagnoses, shared controls.
- **GSE191276:** Three cases, three individual controls and one pooled-parent
  assay.
- **GSE152427:** RAW archive is reference-only; cross-modal links held.

The source catalogue reports GPL13534 for the HM450 sources, GPL21145 for
GSE218186 and GSE152427, and GPL23976 for GSE191276. A platform accession is
not an independent cohort, and array counts are not independent-participant
counts. The [existing T03 design][t03] owns the Sotos–Weaver comparison and
shared-control requirements.

## Exact files at the frozen Hub revision

Paths are relative to `edithatogo/rare-omics-atlas`. Each link below resolves to
the immutable revision above. Full per-file redistribution wording and the
publisher's Git source revision are in the JSON reconciliation.

### GSE97362 — Kabuki, CHARGE

Measured modality: `DNA_methylation`.

- [GSE97362_RAW.tar][file-1]
  - Class: raw; 2,181,539,840 bytes.
  - SHA-256: `521fb68f049c69d3911bc8b91f010e81cb76caa7092436a823632c11249da7c7`.
  - Original IDAT intensity archive; ancillary platform files may be included.

### GSE116300 — Kabuki

Measured modality: `DNA_methylation`.

- [GSE116300_RAW.tar][file-2]
  - Class: raw; 565,248,000 bytes.
  - SHA-256: `82742b84a4e9b7f352afad1e54524673517e14031e972df7d0facfe59757f326`.
  - Original IDAT intensity archive; ancillary platform files may be included.
- [GSE116300_18.05.30.for.GEO.processed.M.values.txt.gz][file-3]
  - Class: processed; 104,368,897 bytes.
  - SHA-256: `5c8976481da7a70e226228bf21429abed090bb2421b1dcd56ffd30b635f36201`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.
- [GSE116300_18.05.30.for.GEO.processed.beta.values.txt.gz][file-4]
  - Class: processed; 94,401,162 bytes.
  - SHA-256: `daf787ecd158c99e39c6b245efcc3a0a94b4b542303c3df023d961892759d7f1`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.

### GSE218186 — Kabuki

Measured modality: `DNA_methylation`.

- [GSE218186_RAW.tar][file-5]
  - Class: raw; 1,082,193,920 bytes.
  - SHA-256: `9c6014691c6bc0838efaca1ea697533ac68c85a86f600c1d69cbe69fa5143ab0`.
  - Original IDAT intensity archive; ancillary platform files may be included.
- [GSE218186_Kabuki_GEO_beta_detPv2.txt.gz][file-6]
  - Class: processed; 468,137,150 bytes.
  - SHA-256: `9eff70a5677bfde70f6ef442497e2eecc47e69e1256675904d3d92648cde5950`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.

### GSE74432 — Sotos, Weaver

Measured modality: `DNA_methylation`.

- [GSE74432_RAW.tar][file-7]
  - Class: raw; 1,230,653,440 bytes.
  - SHA-256: `5d6722ffd3b71178d44e93866389c2912e9e0d51599260a64a65719c1a3010c8`.
  - Original IDAT intensity archive; ancillary platform files may be included.

### GSE191276 — Sotos

Measured modality: `DNA_methylation`.

- [GSE191276_RAW.tar][file-8]
  - Class: raw; 103,802,880 bytes.
  - SHA-256: `1ce0e9293bc87be606766ac3ae3b2c29d80e8f7864637cfb7ae6f08162853e40`.
  - Original IDAT intensity archive; ancillary platform files may be included.
- [GSE191276_Matrix_signal_intensities.txt.gz][file-9]
  - Class: processed; 41,838,553 bytes.
  - SHA-256: `c68752ec5568050f8fbe3d72aeb28311d0b3a991dfa7ffd7f8815364e2a9bcce`.
  - Source signal-intensity matrix; not a qualified normalized beta/M output.

### GSE152427 — ADNP

Measured modality: `DNA_methylation`.

- [GSE152427_Matrix_Signal_Intensities.txt.gz][file-10]
  - Class: processed; 244,254,905 bytes.
  - SHA-256: `57ace49620c68a959d8000998f2179ca40a3a092a60a21e8d3a074c65cc66f22`.
  - Source signal-intensity matrix; not a qualified normalized beta/M output.

Held: `GSE152427_RAW.tar`. Reference-only GPL21145 vendor archive, zero IDAT
measurements; retain locator.

### GSE191274 — Sotos RNA companion

Measured modality: `expression`.

- [GSE191274_Raw_counts.txt.gz][file-11]
  - Class: processed; 4,175,499 bytes.
  - SHA-256: `932a632462eb9eb1b68c3e072f3f51165a760396f7c03996751e0cae1c042caf`.
  - Source expression/count matrix; raw in a filename does not mean reads.

### GSE152421 — ADNP RNA companion

Measured modality: `expression`.

- [GSE152421_raw_counts.txt.gz][file-12]
  - Class: processed; 1,893,546 bytes.
  - SHA-256: `0098a912debcbed60d5ffe9dc4dd108111ccba1d6352ea7d6be12efbdbc471ca`.
  - Source expression/count matrix; raw in a filename does not mean reads.
- [GSE152421_processed_data.txt.gz][file-13]
  - Class: processed; 3,687,180 bytes.
  - SHA-256: `7e43a768c33dcc1b7573ad0148fdec4ce7af5c86f7fd4aaefae53e86fe98c2d4`.
  - Source expression/count matrix; raw in a filename does not mean reads.

### GSE199836 — Kabuki/KMT2D, KMT2B comparator

Measured modality: `DNA_methylation`.

- [GSE199836_significant_diffmethsite_betavalue_KMT2B.tsv.gz][file-14]
  - Class: processed; 207,642 bytes.
  - SHA-256: `c080a3debb64ccef8946a649e2315453917b7073266684c94ab5d2b2ac913d41`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.
- [GSE199836_significant_diffmethsite_betavalue_KMT2D-and-KMT2B_withoutKMT2D5.tsv.gz][file-15]
  - Class: processed; 92,162 bytes.
  - SHA-256: `296720172d7eeb47f304761bee2a87e735a9eaacc873101c0f5b09e424cf91ef`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.
- [GSE199836_significant_diffmethsite_betavalue_KMT2D.tsv.gz][file-16]
  - Class: processed; 11,260 bytes.
  - SHA-256: `4e72df1e167a7102db1e521edad4a0afefd45a4d0e36bf8fdb764388ae81d8bf`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.
- [GSE199836_significant_diffmethsite_betavalue_KMT2D_withoutKMT2D5.tsv.gz][file-17]
  - Class: processed; 16,151 bytes.
  - SHA-256: `bd02d99f97c71abb62da20ac88bcf7c6d1060b0a7d56a57a75697d1e497701fd`.
  - Source-provided methylation summary; preprocessing/QC qualification separate.
- [GSE199836_RAW.tar][file-18]
  - Class: processed; 3,776,665,600 bytes.
  - SHA-256: `62883568342f3e176c04ef98e08b39b5b35bd415ecf6d765c3c1aa537ca3008c`.
  - 49 processed methylation coverage files; original sequence reads separate.

### GSE289158 — Kabuki neural model, histone ChIP companion

Measured modality: `chromatin_marks_or_occupancy`.

- [GSE289158_RAW.tar][file-19]
  - Class: processed; 13,139,374,080 bytes.
  - SHA-256: `4e043e3a1cdd43fadb03d249fc18d82c4a163addfb9e3d7cf2e322402e4773bd`.
  - 18 H3K4me1 ChIP bigWig tracks; not DNA methylation or raw sequence reads.

### GSE289159 — Kabuki neural model, RNA companion

Measured modality: `expression`.

- [GSE289159_GeneCounts_allSamples.txt.gz][file-20]
  - Class: processed; 5,769,025 bytes.
  - SHA-256: `78d57dbb3d3d5d9f18ae3ccd23ad49c3188e2c0484daaf2555944078a8b3c9d3`.
  - Source expression/count matrix; raw in a filename does not mean reads.

## Reconciliation with earlier registers

The [source register][source-register] opens with the historical 22 November
three-archive receipt. It is not the current Hub transfer inventory. Later
immutable manifests now establish the additional Sotos/Weaver and ADNP files.
The catalogue's `download_verified=false` fields describe metadata collection;
changing those historical fields would conflate separate evidence.

The original owner-confirmed research-use determination covers all 29 accessions
in the rights register. It does not assign a blanket public redistribution
licence. Each preserved object retains its exact existing release basis.
GSE199836 has a separate source-specific release review rather than membership
in that 29-accession determination. Public access, research use, redistribution
and scientific admission stay separate in the output.

`RAW` in a filename is not an assay or processing classification. In particular:
GSE199836 has 49 processed methylation coverage files; GSE289158 has 18 H3K4me1
ChIP bigWig tracks. Neither archive is raw sequence reads. The RNA companion
count files remain expression measurements, and matching names do not establish
participant or specimen pairing. The source-specific format receipts are bound
in the reconciliation's `source_bindings`.

## One existing intake route

Reuse the [registered input pipeline][pipeline] and
[source-bound publisher][publisher] through the existing trusted
[publish-hf.yml][workflow]. This report is a read-only planner, not another
collector or publisher.

1. Resolve an exact reviewed object in the existing pipeline and release
   manifest, including source URL, bytes, SHA-256, destination and redistribution
   basis. No source listing alone grants copy authority.
2. Compare the selected object with the frozen Hub content identity. The
   current plan records **20 `skip_exact` decisions** and no copy request.
3. Reuse an exact content duplicate, recording the existing path. A conflicting
   object at the same path, missing checksum or missing approval is held;
   nothing is overwritten. A duplicate of a planned copy records
   `reuse_after_planned_copy` with that unexecuted prerequisite; it is not
   reported as content already preserved.
4. Only `copy_approved_missing` objects can be proposed to the existing
   publisher. Its preflight, source checks, measured disk budget, immutable
   readback and review controls still apply. The planner performs no network
   transfer or Hub mutation.
5. Keep reference-only and other held objects with reasons. In this inventory
   the ADNP vendor archive remains a locator, not a measurement download.

To replay the frozen audit without network access:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/methylation_catalogue_reconcile.py \
  --snapshot \
  research/qualification/methylation-catalogue-2026-12-18/hub-observation.json \
  --out /tmp/methylation-reconciliation.json
```

The output must be a fresh path. The command validates manifest/catalogue bytes,
provenance, completeness and hash/size correspondence; a changed current
registration or local release manifest fails closed. Mutable Hub revisions and
ambiguous path/content identities are rejected.

## Venomics label audit only

The existing V02 source registry labels clinical observations, genome/reference
metadata, transcriptomes, venom composition and proteomics. None of those
inspected labels explicitly documents measured DNA methylation. VenomSeq
GSE126575 is human cell-line expression after venom treatment; Alatina is a
transcriptome/reference source; the Bothrops benchmark and PXD003403 are
proteomic evidence. Genomic reference annotation is not a methylation assay.
The complete inspected labels and their registry references are retained in
`venomics_labels` in the JSON report.

This bounded label finding is bound to the reviewed registry SHA-256; changed
labels stop the replay for a new review. It makes no claim that venom methylation
data do not exist elsewhere. No additional venom-specific source was acquired
or mirrored.
Chromatin marks, expression and proteomics are not relabelled as DNA
methylation, and cross-stream scientific milestones are unchanged.

## Validation and limits

The actual focused suite passed 15 tests, including duplicate-content reuse,
missing approval, conflicting hashes, immutable revisions, incomplete metadata,
reference-only ADNP, filename/modality distinctions and overwrite protection.
Ruff lint/format and strict Pyright checks passed. Focused branch-aware coverage
was 96.40% (227/233 statements and 121/128 branch outcomes), not repository-wide
coverage or receiving-main acceptance. Full repository/native/hosted acceptance
belongs to the integrating work package.

[hub]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/4cdaf92ff3c20d8e1145cb48c9a365aba1511623
[source-register]: ../../datasets.md
[t03]: ../../../conductor/tracks/t03-comparison/spec.md
[pipeline]: ../../experiments/pipeline.json
[publisher]: ../../../tools/hf-release/README.md
[workflow]: ../../../.github/workflows/publish-hf.yml
[file-1]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE97362/GSE97362_RAW.tar
[file-2]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE116300/GSE116300_RAW.tar
[file-3]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE116300/GSE116300_18.05.30.for.GEO.processed.M.values.txt.gz
[file-4]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE116300/GSE116300_18.05.30.for.GEO.processed.beta.values.txt.gz
[file-5]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE218186/GSE218186_RAW.tar
[file-6]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE218186/GSE218186_Kabuki_GEO_beta_detPv2.txt.gz
[file-7]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE74432/GSE74432_RAW.tar
[file-8]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE191276/GSE191276_RAW.tar
[file-9]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE191276/GSE191276_Matrix_signal_intensities.txt.gz
[file-10]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE152427/GSE152427_Matrix_Signal_Intensities.txt.gz
[file-11]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE191274/GSE191274_Raw_counts.txt.gz
[file-12]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE152421/GSE152421_raw_counts.txt.gz
[file-13]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE152421/GSE152421_processed_data.txt.gz
[file-14]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE199836/GSE199836_significant_diffmethsite_betavalue_KMT2B.tsv.gz
[file-15]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE199836/GSE199836_significant_diffmethsite_betavalue_KMT2D-and-KMT2B_withoutKMT2D5.tsv.gz
[file-16]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE199836/GSE199836_significant_diffmethsite_betavalue_KMT2D.tsv.gz
[file-17]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE199836/GSE199836_significant_diffmethsite_betavalue_KMT2D_withoutKMT2D5.tsv.gz
[file-18]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE199836/GSE199836_RAW.tar
[file-19]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE289158/GSE289158_RAW.tar
[file-20]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/4cdaf92ff3c20d8e1145cb48c9a365aba1511623/bronze/geo/GSE289159/GSE289159_GeneCounts_allSamples.txt.gz
