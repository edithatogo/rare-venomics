# Early immunotherapy RNA-seq: GSE240503 source intake

This release makes the public processed workbook, source article, original
analysis-code archive and qualified scientific metadata available as a
separate T06 source. It does not pool this study with the completed GSE92866
whole-blood benchmark or admit a new biological analysis.

| Source component | Disposition |
| --- | --- |
| Processed workbook | Complete original; 18,763 features × 187 assays |
| Biological units | 38 source-labelled people: 10 healthy, 14 venom allergy, 14 pollen allergy |
| Assay | Sorted human CD4 Th2-cell RNA-seq; NextSeq 500 / GPL18573 |
| Sample and series metadata | Scientific projections preserving all non-contact lines exactly |
| Article | Original PMC11599746 XML; DOI 10.1038/s41467-024-54684-2 |
| Linked code | Original Zenodo 13926742 archive and record; inspected as text only |
| Restricted CyTOF | Not acquired; separate source conditions remain |
| Scientific admission | Pending source-specific measurement and design qualification |

All 3,508,681 measurement cells are finite. The workbook includes 1,063,856
negative values and no integer-valued measurements, excluding a raw-count
interpretation. The original study describes TMM/voom processing. A new model
must qualify the exact exported measurements and applicable weights before
choosing a likelihood or transformation.

Visit codes are group-dependent: `T1` means 8 hours in healthy and venom-allergic
participants and 24 hours in pollen-allergic participants. Repeated assays
remain nested within the source-labelled person. The paper's broader
44-person multiomics study is not the deposited RNA-seq denominator.

The [initial source qualification](https://github.com/edithatogo/rare-venomics/blob/main/research/qualification/gse240503-2026-12-11/README.md) and independent
full-rectangle checks retain the exact original identities and complete unit
audit. The additive code qualification records what the subsequently acquired
code establishes, and what remains unavailable. The initial report's statement
that the code was not yet acquired is a preserved earlier-stage observation;
the later source record and static inspection document the acquisition.

See [NOTICE.md](NOTICE.md) for separate GEO, article and code reuse bases,
including the Zenodo CC BY 4.0 versus archived README MIT statements. Original
code was not executed. No source licence, source value or prior analysis
freeze was silently rewritten.

The manifest contains complete byte sizes and SHA256 values. Metadata and
qualification are under this release; original sources are under
`bronze/geo/GSE240503/` and `bronze/zenodo/13926742/`. Publication is complete
only after the existing publisher creates and verifies an immutable Hub
revision.
