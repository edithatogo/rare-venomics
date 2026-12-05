# T01.01b nMOST logical duplication and sample-axis receipt

Observed [run 47524767532](https://github.com/edithatogo/rare-venomics/actions/runs/47524767532), job 145688786856, candidate a7fdaeaccd64b49cc4adeb44100969f0652213de. Six synthetic tests and the actual source qualification passed. Independently downloaded artifact 15935041978 and inspected its single JSON member; exact archive/JSON hashes and source file hashes are preserved in the [machine-readable receipt](lysosomal-nmost-design-receipt-2026-12-05.json).

## Source-family decision

Both exact CC BY 4.0 workbooks returned from Zenodo 13905094 have identical worksheet memberships. All 1,376,732 proteome, 452,115 lipidome and 772 phenotype populated cells compare equal by coordinate, typed stored value and formula/cache identity; 14 Index cells match and five differ. No one-sided populated cells. This is not bitwise identity, formatting equivalence, or a claim about unobserved raw acquisition files. Prefer the published Table S2 as the candidate representation of the measurement family; retain the S5 alternate index variant and both source hashes. Never pool these copies or count them as replication.

## Sample-axis decision

Each workbook has 192 populated phenotype data rows, 192 distinct nonblank sample text keys, zero missing/duplicate key rows, 192 genotype declarations and 34 distinct declared genotype labels. Both named matrices have a unique best matching header at row 1, matching all 192 phenotype keys exactly once. Four additional populated proteome columns and five lipidome columns are not sample-key matches. All 192 source keys overlap between the two modalities. Treat this as eligibility for source-key paired curation, not proof of specimen equivalence or 192 independent cultures. No source cell values were exported.

## Published-design reconciliation and provisional scientific direction

[Kraus et al., Science Advances 2025](https://doi.org/10.1126/sciadv.adu5787), PMID 39841834, reports 38 validated engineered mutants, including homozygous, heterozygous and in-frame deletions. The authors used independent culture quadruplicates and 15 acquisition sets with parental controls and instrument QC; their overall study describes 318 whole-cell extracts and analyses across 33 mutant lines. These publication-level counts must not be substituted for the exact 192 workbook keys or used to infer per-line culture counts. Confirm the declared genotype labels, clone identities, culture/assay relationships, acquisition sets and control reuse against Table S1 and actual source metadata. A deletion label alone does not establish biallelic loss of function.

The original paper already performed genotype-level proteo-lipidomic correlations and mechanistic analysis, including autophagy, NPC1/NPC2 and mitochondrial signatures. Repeating those correlations is a reproduction benchmark, not a novel mechanism. Provisional question: what genotype-specific effects transfer between the HeLa and differentiated neuronal models after matching feature identities, source-specific controls, clone/culture groups and measurement units? Use separately estimated effects and uncertainty, rather than pooling normalized intensities across incompatible studies. Overlapping authors and model references preclude treating the neuronal atlas as independent laboratory or clinical replication. Later validation requires appropriately qualified patient-derived evidence.

Before N1: obtain exact group-size/batch/replicate declarations and genotype/resource joins, identify which features and contrasts are measured versus derived, qualify missing/error semantics and the selected analysis method, recheck prior art and institutional research scope. This is a source qualification receipt and provisional direction, not N0/N1 completion, an executed scientific analysis, a publication claim, or a cohort admission.

Strict CI on this receiving candidate must still pass; preserve exact source and regression receipts separately.
