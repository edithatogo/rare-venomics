# T01.01b nMOST design reconciliation — 5 December 2026

[PR #109](https://github.com/edithatogo/rare-venomics/pull/109), receiving base 4d18daee795f1352afed863c25a428616dc15836. [Merged #108](https://github.com/edithatogo/rare-venomics/pull/108) and receiving Strict CI 47523984460 passed. Exact structural artifact 15934345830 (run 47523549063), independently inspected: 18 verified workbooks, 123 worksheets. Rely on the version-specific [two-workbook manifest](../registries/lysosomal-nmost-design-input-2026-12-05.json). The nMOST S2 and S5 file checksums differ; equal dimensions are not evidence of independent replication.

RED: run [47524542196](https://github.com/edithatogo/rare-venomics/actions/runs/47524542196), job 145687947706, failed on the expected absent design module. Source job skipped. No source data admitted.

## Bounded execution

Reuse the existing standard-library XLSX helpers rather than adding dependencies or a persistent ingestion engine. Compare the actual two pinned model workbooks by cell coordinate, resolving shared and inline text strings, retaining typed stored values and formula/cache identity (never evaluating formulas). Distinguish changed, left-only, right-only and equal cells; compare sheet membership independently. This does not compare formatting, infer numerical equivalence, or prove biological duplication. Reject duplicate or unordered coordinates and respect source size limits.

For the known PhenoData sample/genotype columns, count exact nonblank text keys, missing keys, duplicates and genotype-label coverage. For each named matrix, identify a unique best overlapping header among rows 1–8, retaining ambiguous and zero-match cases as such; report distinct matching keys, duplicate matches and keys absent from each matrix. Cross-modality key overlap is a string linkage signal, not proof of a common specimen or independently cultured unit. Retain aggregate receipts only, no source cell values or participant records.

Use free standard hosted runners and fixed Zenodo egress. Check source identity, explicit CC BY 4.0, upstream MD5 and previously observed SHA-256 before reading. No file mirror, raw clinical transfer, effects, hypothesis tests, biological independence, or N1 freeze. Next after actual source receipt: determine which workbook should represent each source experiment, validate declared replicate/control relationships with the original paper and resource/genotype tables, and hold all unresolved culture/clone/assay associations. 
