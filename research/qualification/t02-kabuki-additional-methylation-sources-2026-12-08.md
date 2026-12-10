# Kabuki additional methylation and developmental reference sources

8 December 2026. Targeted public-source search, not exhaustive systematic
review. This expands the [age and QC panel
plan](t02-age-qc-panel-2026-12-08.md); no additional science or dataset transfer
is claimed. Existing rights register remains authoritative; leads below require
direct file/source/rights admission before adding to the 29-accession qualified
catalogue.

1. Source:
   [GSE199836](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE199836),
   [Lee et al. 2022](https://doi.org/10.2217/epi-2021-0521)

   Observed availability and denominator: Original article data statement
   identifies FASTQ and Bismark CpG coverage/selected region files: 29 healthy
   controls, 10 KMT2D and 10 KMT2B samples at study level; one comparative
   figure uses 9 KS1, so reconcile attrition and exact deposited assays. Direct
   GEO open challenged by browser verification; no actual file retrieval.
   Already a lead in the earlier experiment plan.

   Role and boundary: First additional sequencing candidate. Targeted TruSeq
   Methyl Capture EPIC on HiSeq, not Infinium EPIC array and not WGBS. Preserve
   per-CpG methylated/unmethylated counts, GRCh37 reference, coverage, mapping
   and source age/independence. Prioritize processed coverage before FASTQ if
   adequate. KMT2B disease specificity and independent measurement transport;
   not same-person assay agreement unless linked.

2. Source: [Hamaguchi et al. 2022](https://doi.org/10.1038/s10038-022-01083-4)

   Observed availability and denominator: WGBS discovery plus targeted capture
   enzymatic methylation sequencing, 65 participants (31 KS, 34 unaffected)
   overall, 130 target regions, 22 regions with 26 candidate genes. Article
   supplements available; underlying datasets on reasonable request. Not 65 WGBS
   samples.

   Role and boundary: Frozen region reference first; potential WGBS/EM-seq
   validation only after source access and appropriate terms. Do not contact
   authors automatically.

3. Source: [EpiSignaLR
   preprint](https://www.medrxiv.org/content/10.64898/2026.10.21.26366070v1),
   [immutable
   repository](https://github.com/millerlaboratory/EpiSignaLR/tree/6615cce4b48ecf1fe4bbaf3fca369a23eb263e7f)

   Observed availability and denominator: Inspected public repository metadata
   and text at 6615cce4b48ecf1fe4bbaf3fca369a23eb263e7f. Kabuki training CSV
   6912 bytes, blob d64bacba93b75fd8f2f164a676a8083b41df65d0, 19 rows/22 fields;
   model metadata blob e549f7c0385d776e891b656b9dd13872775dab2f confirms 9
   cases/10 controls. BED blob 259d75b471f0224a011332d21ff498a783196a00;
   held-out predictions and model artifacts also listed. No raw modBAM/FASTQ
   availability verified.

   Role and boundary: Reduced training features, not independent test
   participants or genome-wide counts. Pin public BED/feature definitions,
   qualify target region coverage and data-specific reuse separately; avoid
   unsafe untrusted joblib/pickle loading. Nanopore-derived regional signature;
   preprint also evaluates PacBio and Illumina 5-base, with repeated technical
   measurements not new people.

4. Source: [Wang et al. 2026](https://doi.org/10.1016/j.ajhg.2026.04.010)

   Observed availability and denominator: 110 individuals with KMT2D variants,
   854 controls; microarrays and long-read sequencing. Publisher data statement
   explicitly says no public deposit due to ethics restrictions.

   Role and boundary: Published reference and potential collaboration, not open
   data. Original cohort expansion, overlap and variant domain/mosaic fraction
   evidence required.

5. Source: [Aref-Eshghi 2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC5788422/)

   Observed availability and denominator: 24 source-pathogenic/likely pathogenic
   cases and 216 matched controls in 450K discovery; GSE97362 used for
   validation. Original study reports collection age. No new public raw cohort
   accession established in this review.

   Role and boundary: Frozen CpG/region reference and possible age-sensitive
   comparison if separate data access. Avoid treating their reuse of GSE97362 as
   new validation.

6. Source: [Niceta et al. 2024](https://doi.org/10.1038/s41431-024-01597-9)

   Observed availability and denominator: Published clinical/genetic metadata
   and signature/mosaicism comparison; DNA methylation data on request due to
   privacy/ethics restrictions.

   Role and boundary: Conditional variant/mosaicism failure-boundary analysis;
   avoid reusing Hildonen cases as independent.

7. Source: [Hildonen 2023](https://doi.org/10.1111/cge.14304)

   Observed availability and denominator: EPIC IC1 7 cases/55 controls already
   GSE218186; IC2 12 cases/13 controls cannot be public due to ethics
   constraints; public training reuses GSE97362.

   Role and boundary: Existing EPIC arm separate from HM450; no new independent
   data from reused participants.

8. Source: [Cuvertino 2025](https://doi.org/10.1371/journal.pgen.1011608),
   GSE289158/GSE289159

   Observed availability and denominator: Paper reports H3K4me1 ChIP-seq and
   RNA-seq in neural differentiation models, not CpG DNA methylation. Existing
   source registry already retains these leads and unresolved modality/file
   inventory.

   Role and boundary: Mechanistic context, not blood-cohort replication, no
   pooling with CpG data.

9. Source: [Mulder et al. developmental
   reference](https://doi.org/10.1093/hmg/ddaa280), E-MTAB-7069

   Observed availability and denominator: Mulder: 5,019 samples from 2,348
   children, HM450, full CpG trajectory results in EpiDelta; 53% of studied CpGs
   changed. Birth samples are cord blood and later samples peripheral blood, and
   age support is discontinuous. Pérez et al., PMID 30626398: 33 EPIC samples
   from 11 children at birth, 5 and 10 years; additional pyrosequencing
   validation. Confirm exact aggregate, age, tissue, source and licence before
   acquisition; no patient-specific cohort admission.

   Role and boundary: Fit/receive a fixed healthy developmental reference
   independently. Use within-support calibration and uncertainty; no imputed
   collection ages or within-person KS claims.

Searches used Kabuki/KMT2D/KDM6A with methylation, WGBS, bisulfite/bisulphite,
capture, enzymatic, arrays, long-read/Nanopore/PacBio, GEO/SRA/EGA, EpiSignaLR,
GSE199836, Aref-Eshghi, Wang, Cuvertino and Hildonen; primary publisher/data
availability and public code/file listings inspected. Some GEO record opens
failed browser verification; no negative inference about availability. Further
direct provider queries/ENA/SRA file inventory, exact licence/rights and
temporal/participant overlap assessment are required. No additional dataset
declared admitted, and no restricted access circumvented.

## Modality-specific receiving plan

Use source-literal and versioned coordinates, probe IDs and genome builds; array
beta/M and sequencing methylated-read proportions have distinct measurement
errors. Preserve methylated and unmethylated read counts, conversion and library
quality, mapping/deduplication, strand/dyad and coverage, measured common CpGs
and frozen regions. For sequencing, use a suitable binomial/beta-binomial or
other justified count-aware method, not automatic conversion to array M-values.
Compare within-study effects and uncertainty on comparable measured scales;
report coverage differences and ascertainment. Paired assay agreement requires
same verified specimen; independent platform transfer is a different estimand.
Freeze definitions before replication, avoid treating unmeasured sites as zero
or imputed observations. No raw genome release by default; use
disclosure-reviewed references. Keep new data secondary until primary E0/N1 and
production readiness.

Supplementary data availability evidence:
<https://pubmed.ncbi.nlm.nih.gov/35506254> confirms Lee's 10+10+29 study-level
denominator; the comparative subset in Fig. 2 is 10 KMT2B, 9 KS1 and 29
controls. GSE direct text and BioStudies route also failed; retain the
source-reported access statement, not a confirmed file inventory.

[Machine-readable source
leads](t02-kabuki-additional-methylation-sources-2026-12-08.json).
