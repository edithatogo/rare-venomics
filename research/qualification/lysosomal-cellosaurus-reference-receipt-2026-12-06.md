# T01.01b — Cellosaurus reference reconciliation (6 December 2026)

Observed [run
47553536904](https://github.com/edithatogo/rare-venomics/actions/runs/47553536904),
job 145778508013, exact candidate a362716c7816993d4d47cc378de85c83c4598164. Four
synthetic parser tests passed; all 59 requested primary identities verified with
61 source calls including two release lookups. Downloaded artifact 15946379106
and inspected its single JSON member. [Minimised machine-readable
receipt](lysosomal-cellosaurus-reference-receipt-2026-12-06.json) retains all 59
reference records, per-response hashes and release provenance. Both release
requests identified Cellosaurus 57.0 (22 October 2026), identical hashes. CC BY
4.0; attribute Cellosaurus/SIB and Bairoch A., J Biomol Tech 2018;29:25–38. No
sample-level data or full response retention.

## Findings and decisions

- All 59 are distinct primary accessions with human species label 9606. Registry
  categories: 34 cancer cell lines, 24 embryonic stem cell lines, one
  transformed line.
- 49 source workbook gene-label signals agree with registry knockout
  annotations. Seven previously unreported source gene labels recovered from
  curated KO fields: KCTD7, CTSA, GBA1, GLA, GM2A, SCARB2 and PPT1 (CVCL_F0Q3).
  These are new reference annotations, not corrections to the historical
  workbook signal receipt. Three records have neither source gene label nor
  registry KO label; do not infer wild type.
- Ten HeLa resource entries explicitly use partial KO: CLN6, CTSA, GBA1, GLA,
  GM2A, GNPTG, SCARB2, SGSH, SMPD1, TPP1. Twenty-three use KO names, 23 use -/-
  names, three have neither. Preserve these categories rather than treat all as
  proven biallelic loss of function. The neuronal name's heterozygous annotation
  is attached to the TMEM192-tagged background, not a basis to infer the
  disease-gene's functional state.
- Registry parent relations: 33 children of CVCL_D1KR (engineered HeLa), 21
  children of CVCL_E3KT (separate neuronal background reference), two children
  of CVCL_D1KT, one parent CVCL_0030, one parent CVCL_C4EK, one no recorded
  parent. CVCL_E3KT, CVCL_C4EK and CVCL_0030 are reference targets outside the
  59 supplied identities; retrieve them only when needed for a defined contrast.
  Same parent does not establish same culture; different parent does not
  establish independence.
- Five model references shared across the resource tables remain explicit:
  CVCL_D1KR, CVCL_D1KT, CVCL_D5EK, CVCL_E3BP, CVCL_E3BQ. No projected
  problematic/caution field was populated, which does not validate
  authentication or absence of contamination.
- #109 established 192 exact source keys common to both omic matrices. This
  reference intake does not join the 192 phenotype rows to the 59 cell-line IDs.
  Next reconcile actual genotype and clone source keys with Table S1,
  acquisition sets, phenotype labels, parental controls, biological/technical
  replication, and model-specific measurement units; hold ambiguous relations.
  No disease inference, N1 or scientific admission.

Current-base full Strict CI/native-hook receipt is required before integration.
The executed source result is not a substitute for scientific, institutional or
device acceptance.
