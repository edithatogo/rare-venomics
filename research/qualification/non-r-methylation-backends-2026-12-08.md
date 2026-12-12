# Non-R-first methylation backend review — 8 December 2026

Owner prefers not to use R. Apply Ponytail full and existing Rust > Julia >
Python > R preference; use suitable native C/C++ engines. Routine R-free
execution is an objective, not a claim of current scientific qualification.
Retain isolated numerical references.

1. Candidate: [SeSAMe2](https://github.com/zhou-lab/sesame)

   Engine: C

   Version / reviewed revision: 2.3.2 / f67137471817

   Disposition: Retain preferred array candidate; QCDPB, QC, DML/CNV, YAME.
   Academic/nonprofit terms and matched annotation versions remain separate.

2. Candidate: [limma-core](https://github.com/edithatogo/limma-rust)

   Engine: Rust

   Version / reviewed revision: 0.1.0 / 1526c2722b4f

   Disposition: Retain owner fork; named-v1 synthetic exchange accepted, actual
   production ingestion and scientific contract remain open.

3. Candidate: [Pylluminator](https://github.com/eliopato/pylluminator)

   Engine: Python

   Version / reviewed revision: 2.2 / 7f542be99260

   Disposition: New prioritized independent array comparator: IDAT, pOOBAH,
   NOOB, dye bias, masks, QC, lift-over. OLS/LMM DMP and distance-based DMR
   differ from empirical Bayes and frozen regions.

4. Candidate: [Bismark](https://github.com/FelixKrueger/Bismark)

   Engine: Rust with external aligner

   Version / reviewed revision: 3.6.0 / 5e8312348946

   Disposition: Rust GA 7 July; 3.6.0 released 29 November. Upstream
   default-path legacy parity claim. Processed COV first; raw reprocess only for
   actual consumer, with pinned aligner/build and flags.

5. Candidate: [Modkit](https://github.com/nanoporetech/modkit)

   Engine: Rust

   Version / reviewed revision: 0.6.4 / 5cecc3fb3a93

   Disposition: Long-read modified-base tags, pileup/bedMethyl and summaries;
   pair/multi DMR not automatically a covariate-adjusted population estimator.

6. Candidate: [Mepylome](https://pypi.org/project/mepylome/0.13.2/)

   Engine: Python

   Version / reviewed revision: 0.13.2

   Disposition: October release; useful array/CNV/reference comparator; not
   entire required pipeline.

7. Candidate: [python-limma](https://pypi.org/project/python-limma/)

   Engine: Python

   Version / reviewed revision: November 2026 release

   Disposition: NumPy/SciPy alternative comparator if needed, no reason to
   abandon existing Rust fork.

8. Candidate:
   [methylprep/methylcheck/methylize](https://github.com/FoxoTech/methylprep)

   Engine: Python

   Version / reviewed revision: historical

   Disposition: Conditional legacy alternative; maintenance concerns, no new
   default.

9. Candidate: [MethylAid /
   missMethyl](https://bioconductor.org/packages/missMethyl/)

   Engine: R

   Version / reviewed revision: existing pinned oracle

   Disposition: Isolated fallback/reference for sample-control and
   probe-bias-aware enrichment. Generic GSEA or QC plots are not equivalent.

Current evidence: [SeSAMe2 package](https://anaconda.org/zhou-lab/sesame), [24
November upstream SeSAMe
vignette](https://www.bioconductor.org/packages/release/bioc/vignettes/sesame/inst/doc/sesame.html),
[Pylluminator paper](https://doi.org/10.1093/bioadv/vbag146), [v2.2 DM
documentation](https://pylluminator.readthedocs.io/en/v2.2/_autosummary/pylluminator.dm.DM.html),
[Bismark
changelog](https://github.com/FelixKrueger/Bismark/blob/5e831234894684bb9361a73040e5ff3101059146/CHANGELOG.md),
[Modkit documentation](https://nanoporetech.github.io/modkit/). Exact GitHub
HEAD/release metadata observed for first five. The November vignette's upstream
parity is against newer annotation; not proof against our pinned mask/SeSAMe
1.28.1. No new method executed. No complete qualified Julia substitute
identified; Julia remains conditional for a real longitudinal/hierarchical
consumer.

## Qualification sequence

1. Reuse current SeSAMe2 and already accepted raw/Q and 65-field technical QC
   receipts. Qualify actual QCDPB named export, annotation/version, min-beads,
   corrected negative controls and pOOBAH/noob backgrounds, fixed denominator,
   sample/probe rejection reasons. HM450 first, EPIC separately. Pylluminator
   2.2 is a bounded independent comparator on same unrelated fixture if a needed
   C operation cannot be received; no imputation. Do not replace prospective
   MethylAid native sample detection screen with pOOBAH or tune thresholds to
   outcomes. Retain sample-control oracle/fallback where necessary.
2. Use existing named-v1 limma-core for admitted M values: exact named design,
   complete family, full rank and >=5 residual df, ordinary/moderated SE, CI,
   nonestimable/NaN dispositions, global moderation and family BH. Compare
   actual production consumer to existing independent synthetic and selected
   method reference, including actual-size and edge cases. No chunk-specific
   moderation, OLS-as-eBayes, or new port.
3. Reuse fixed-region consumer and native coordinate contract; no changing
   region method to suit a package. Preserve probe multiplicity and bias for
   pathway tests; no verified non-R equivalent to the selected missMethyl
   gometh/gsameth found, so isolate that oracle or narrow claim.
4. GSE199836 original Bismark coverage counts first. Bismark Rust 3.6.0 only for
   needed raw reads, pinned aligner, reference,
   conversion/mapping/duplicate/coverage evidence. Modkit for admitted
   ONT/PacBio modified-base input with MM/ML thresholds and chemistry-specific
   semantics. Neither is a complete statistical model for biological-unit,
   count-aware cohort inference.
5. Hosted GitHub Actions for eligible public reference/technical/synthetic work.
   Actual human measurement processing needs documented applicable workload
   handling conditions; use official isolated self-hosted runner if required.
   Desktop Commander not required. Capture runtime/package/source pins,
   numerical and resource evidence, failures and receiving checks. No new
   dependency, new orchestrator or blanket scientific admission.

Ponytail: reuse native C/Rust implementations and existing reference receipts
first; new Python package only for a named unresolved comparison. Source review
is not a runtime benchmark; selected backend and N1 remain held.
