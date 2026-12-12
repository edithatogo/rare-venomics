# GSE240503: additive qualification of the original analysis code

Date: 11 December 2026 (Australia/Brisbane). Scope: acquisition and static source qualification only.

The original SysTACT code clarifies how its authors defined filename batches and processed expression measurements. It does not supply the missing data needed to reproduce the deposited workbook or admit a new response analysis. All archive members were treated as text or bytes; no third-party code was executed, sourced, imported or installed. The previously accepted GSE240503 qualification and GSE92866 N2 files remain unchanged.

## Acquired originals

The [official Zenodo record 13926742](https://zenodo.org/records/13926742) provides [systact-code.zip](https://zenodo.org/api/records/13926742/files/systact-code.zip/content). Its 55,165 bytes have SHA256 `90145dbc5cff1cc273e7bd6fcb21e305176d39ed464d2ec64a85f61d10cdfb66`. The provider MD5 agrees; ZIP CRC passes for all 58 members, comprising 38 files and 20 directories. The retained API metadata is 3,904 bytes with SHA256 `60370d48968817f13f65b7a240c855acec7d832897aa58662ee260b7c71658c0`.

The companion `code-qualification.json` binds seven relevant original members by path, byte count, SHA256 and line count, and binds each finding below to exact line spans. All paths in the following table are relative to the archive's `systact-main/` directory.

## What the code establishes

| Question | Original evidence | Qualification |
|---|---|---|
| What do the filename prefixes mean? | `batch_effects/batch_effects.R`, lines 15–16, 45–47 and 110–114 | The authors name the leading underscore-delimited filename token **batch** and use it to colour expression PCA. This resolves their naming convention; extraction and library-preparation batches remain unavailable. |
| Do these labels correspond to the deposited filenames? | `read_summarization/read_summarization.R`, lines 5–42; retained GEO sample metadata | All 20 directory-token families correspond to the 20 GEO filename-prefix families after removing one literal `_pilot_study` suffix. This is an aggregate string comparison, not a participant-by-batch map. |
| What measurement-processing path is shown? | `limma/limma.R`, lines 41–60 | The script constructs a DGEList, filters by expression using its design, recalculates retained-gene library sizes, applies the normalisation call under a TMM comment, runs voom and assigns its expression component to a plain matrix. |
| Are observation weights carried to the shown fit? | `limma/limma.R`, lines 58–60 and 79–80 | The repeated-person correlation and fit receive the plain expression matrix. These calls have no explicit weights argument or transfer of voom weights. This is a fact about the inspected branch, not proof about every execution used for the publication. |
| Was batch adjustment demonstrated? | `batch_effects/batch_effects.R`, lines 83–114; `limma/limma.R`, lines 23–35 | The shown designs have no batch term. The batch script ends with a PCA diagnostic; it does not establish successful batch correction or absence of batch effects. |
| Does the code identify the exact GEO export? | `limma/limma.R`, lines 62–74 and 133–142; bounded archive scan | Gene-name mapping and differential-result exports appear, but no complete expression-workbook export or exact deposited filename was found. The negative, continuous deposited measurements are compatible with the described expression path; exact exported stage and cell-level identity remain unverified. |

The read-summarisation file calls featureCounts with built-in hg38 annotation and saves a count workspace (lines 44–45). Neither that workspace nor the upstream alignments is included. Across 35 text members, bounded literal/regular-expression scans found no deposited workbook basename, explicit weights token or common XLSX-export call. These checks do not prove the absence of every possible dynamic export mechanism.

## Unresolved dependencies and source stages

The archive lacks the original counts, `workspace_outliers.RData`, the demographic workbook, observation weights, library sizes and an exact workbook-export binding. The demographic file is needed for the shown age, sex, smoking and other covariates (`batch_effects.R`, lines 49–76). The scripts write `targets.txt` from those covariates; that generated file is not an additional independent input. No dependency lock or session record is included. The README says the code was tested with R 4.2.0 and requires supplied input data and installed packages (lines 85–86 and 100).

Source-stage differences remain explicit:

- The batch branch allocates **188 assays and 39 people**; the acquired GEO matrix has **187 assays from 38 source-labelled people**. The later gene-level script removes one named pollen participant/visit, which is compatible with an assay-stage change but does not explain the donor-count difference or identify the exact exported workspace.
- The PCA branch indexes **18,345 expression columns**, whereas the deposit contains **18,763 feature rows**. That constant is not a new filtering rule for the deposit.
- The model code assigns **0.3** to the first venom/control post-baseline visit, while GEO specifies **8 hours**. Both source representations are retained; approximate model coding does not redefine collection timing.

No missing participant, demographic row, batch assignment or cross-study identity was inferred. No participant-labelled derived table was produced.

## Rights, access limits and disposition

Zenodo describes the open code record as **CC BY 4.0**. The archived README asserts **MIT** at lines 81–82; no standalone MIT licence text is included. Both original notices are preserved. This qualification does not resolve their scope or priority or replace either notice.

The integrator reports two Europe PMC supplementary-archive timeouts and a legacy OA endpoint HTTP 404. No source-data supplement, demographic table or weight/count map is claimed from those attempts.

The additional code is acquired and qualified as provenance. Quantitative replay and any new biological design remain unadmitted. This additive record supports the independent GSE240503 source inventory and does not change the accepted GSE92866 results or their interpretation.
