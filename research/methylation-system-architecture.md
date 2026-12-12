# Assay-aware methylation system — five-stage architecture

**Owner direction, 9 December 2026. Design, not implementation acceptance.**
SeSAMe.rs is the native array engine within Rare Venomics' broader methylation
pipeline. Reuse the existing [medallion](medallion-layout.md),
[interoperability](interoperability.md), [cross-measurement
plan](qualification/cross-measurement-integration-2026-12-08.md), [SeSAMe.rs
roadmap](sesame-rs-roadmap.md), [Cargo workspace
contract](contracts/sesame-rs-workspace.md), source catalogue, Conductor and
trusted publisher. Computational stages do not define new storage tiers or a
second workflow engine.

## 1. Inputs through interpretation

1. Stage: 1. Original input

   Arrays: Immutable IDAT channel pair, native sample sheet, manifest and
   controls; legacy CEL/text/pair require specific methylation assay semantics,
   not automatic Infinium compatibility

   Short-read bisulphite/enzymatic: Original eligible FASTQ or supplied
   counts/coverage, conversion/chemistry, reference, capture and directionality;
   reuse source counts where sufficient

   Direct long-read: Eligible modBAM/bedMethyl first; POD5 or PacBio
   subread/HiFi/kinetic inputs only for justified actual calling; pin
   caller/model/chemistry

   Existing owner: T08/T01/T09: source, rights, checksum, identity, Bronze

2. Stage: 2. Extraction/alignment

   Arrays: SeSAMe.rs CPU parser, typed signal arrays, manifest mapping; exact C
   and R SigDF/RGChannelSet comparators where fields match; no genome alignment

   Short-read bisulphite/enzymatic: Existing trimming if needed, Bismark
   Rust/external aligner or qualified bwa-meth; pinned reference/flags and
   library-specific duplicate/overlapping-mate policies (RRBS/UMI/amplicons
   differ); native BAM, COV/counts

   Direct long-read: Existing aligned modBAM preferred; ONT Dorado or
   appropriate PacBio caller if needed; verify actual MM/ML, model and
   alignment; Modkit pileup; preserve class and eligible haplotype evidence

   Existing owner: T01/T07: versioned Silver candidate intermediates

3. Stage: 3. QC/normalization

   Arrays: CPU QCDPB, original signals, bead/control/probe masks and status;
   BMIQ/funnorm/ComBat as distinct explicit alternatives

   Short-read bisulphite/enzymatic: Exact integer methylated/qualified coverage,
   conversion/mapping, depth and library-specific QC; no universal 10x cutoff

   Direct long-read: Modification class, valid coverage, canonical/other mod,
   no-call, failed, deletion and different-base categories; context/strand,
   thresholds and caller

   Existing owner: T01/T07: admitted observed Silver separate from candidate and
   derived views

4. Stage: 4. Statistical models

   Arrays: Named limma CPU v1, optional calibrated WLS in separate producer
   contract; DMP, fixed-region or independently qualified DMR, CNV and clock
   endpoints

   Short-read bisulphite/enzymatic: Biological-unit count-aware inference: DSS
   beta-binomial reference, existing RADMeth qualification or methylKit logistic
   with explicit overdispersion; edgeR only specifically qualified paired
   methylated/unmethylated negative-binomial design, not a beta-binomial
   substitute

   Direct long-read: Modification-specific count-aware inference; haplotype
   analysis separately qualified, not independent replicate reads/haplotypes

   Existing owner: T02/T03/T04/T05/T07: Gold complete effects, uncertainty,
   held/failed family

5. Stage: 5. Interpretation

   Arrays: Pinned coordinate/gene mappings; missMethyl probe-bias-aware
   enrichment; motifs, cell fractions, clocks and visualizations as qualified
   consumers

   Short-read bisulphite/enzymatic: Actual measured coverage/region universe and
   selection-aware enrichment, not automatic array probe-bias correction

   Direct long-read: Modification/region/haplotype-specific context and
   compatible measured endpoints

   Existing owner: T03/T05 and T09: Gold interpretation and evidence

Reuse [Bismark](https://github.com/FelixKrueger/Bismark),
[Modkit](https://github.com/nanoporetech/modkit/blob/master/book/src/intro_pileup.md),
the pinned [non-R backend
review](qualification/non-r-methylation-backends-2026-12-08.md),
[DSS](https://bioconductor.org/packages/release/bioc/vignettes/DSS/inst/doc/DSS.html)
and
[methylKit](https://bioconductor.org/packages/release/bioc/vignettes/methylKit/inst/doc/methylKit.html).
[Dorado](https://github.com/nanoporetech/dorado) already has GPU-oriented
basecalling and modified-base models; that is a separately governed external
Stage 2 route, only when needed, not a GPU dependency of the CPU array engine or
permission to allocate a runtime. No assumption that a legacy format or BAM
implies methylation calls.

## 2. Master intermediary

Use one typed envelope, different measurement payloads. Common identity: source
snapshot/hash -> study -> documented biological unit -> specimen/time/tissue ->
assay/technical replicate -> original platform feature -> mapped measured locus
or frozen region. Preserve original full IDs including replicated probe suffix,
assembly/version/contig, coordinate convention, CpG dyad/strand/context,
modification chemistry, mapping and uncertainty. Unknown identities and
ambiguous or absent loci stay explicit. A parsed artifact is not an admitted
cohort.

- Array: raw channel/address/mean/SD/bead/control observations, corrected
  methylated/unmethylated signal, beta, declared statistical M-value scale and
  offset/clipping, detection and mask/status. Intensity M is not statistical
  M-value.
- Short-read: exact k methylated and n qualified coverage, unmethylated counts
  and conversion/filter status. n=0/no observation differs from observed zero;
  unknown counts stay null. Percentage-only data cannot fabricate denominator.
- Long-read: class-specific valid, modified, canonical and other modification
  counts, native N_fail/N_nocall/N_delete/N_diff where supplied, thresholds,
  caller/reference and context. Preserve eligible per-read/phase evidence and
  independent status. Multiple modification classes are not automatically
  independent binary samples.

No forced count-to-float M conversion. Standard bisulphite/EM and usual arrays
may measure combined modified cytosine, not independently 5mC/5hmC; compare
compatible classes only. For paired specimens qualify measurement
bias/agreement. For independent cohorts estimate each study's adjusted effect
and uncertainty on comparable prespecified marginal scale, then transportability
on frozen common measured loci or regions. Log odds, M-value coefficients and
percentage-point effects differ. Do not pool unrelated controls, confounded
platform/disease or technical replicates. Preserve within-study design,
independence and selection.

## 3. Existing medallion enhancement

Bronze preserves originals or source links with exact rights/checksums; original
supplied processed matrix is still Bronze as source artifact. Generated
alignment/calls/signals, named QC and counts are Silver candidates until their
scientific gate passes. Observed Silver is immutable; separately version
normalized, posterior, precision-weight and imputed views. Gold records effects,
variance/SE/CI, complete tests/holds, benchmark receipts, annotation and
interpretation. All outputs bind source, axes, method/version/options and
hashes. No automatic publication or data admission.

Use Arrow IPC and compatible buffers for typed interchange; Parquet for
compressed sample/feature/mapping/status/results tables; labelled dense/chunked
arrays with optional Zarr for actual large slicing workloads. Avoid melting
every dense CpG x assay cell into rows for the sake of a storage format. Count
payloads can be sparse or chunked if unmeasured semantics remain explicit. faer
views on contiguous FP64 arrays can borrow the same values as limma; exact
integer counts go to count-aware solvers. Decoding/compression/gathering and
incompatible layout may copy; test and measure. R SigDF/RGChannelSet,
SummarizedExperiment/BSseq, AnnData/H5AD and native formats are versioned
adapters, not authority over original identity. No mandatory Python/R runtime
for CPU storage or new lakehouse, catalogue service or HF repo. BigWig/BED plots
retain build/coordinate/units and missing coverage; never infer from rounded
track alone.

## 4. Conditional downstream modules and risks

ComBat, SVA covariates and design adjustment are different estimands/operations.
Preserve original observed-only reference, prevent fit/holdout leakage and
reject non-identifiable batch/disease confounding. Cell deconvolution (EpiDISH
or compatible FlowSorted reference) estimates composition, not observed cell
counts; qualify tissue/reference, uncertainty and whether composition is a
mediator before adjustment. DMRcate, comb-p, bsseq and metilene differ in
smoothing/region selection and nulls; no automatic smoothing over rare isolated
loci. Preserve rare-variant/structural holds, full unfiltered original results
and complete specified family. Pathway enrichment uses actual tested
locus/region universe and gene opportunity/probe multiplicity; TF motifs use
frozen sequences and matched length/GC/coverage background; clocks require
coverage/tissue/overlap/calibration/rights. CNV inference needs separate
evidence; low total intensity alone does not diagnose deletion. No new toxin
design or optimization.

## 5. Bounded receiving order

Reuse T01/T08/T09 exact source receipts (do not reacquire wholesale for format
changes). T07 receives SRS-01–08 reader/CPU stage parity and typed storage
roundtrip, then existing named limma v1 adapter and separately qualified count
and weighted producers. T02 performs only admitted measurement-specific
QC/design/E0–E3/N1; optional normalization, Bayes, downstream accelerators or ML
do not block an existing qualified reference. T03/T04/T05 receive compatible
effects and optional models/interpretation with exact method and full-family
validation. Use the existing versioned experiment envelope, actual failed/held
records, renderer and trusted publisher. No new scientific graph, source
transfer, runtime, dependency, N1 freeze or publication from this plan.
