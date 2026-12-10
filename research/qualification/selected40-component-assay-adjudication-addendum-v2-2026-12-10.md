# Component-based assay adjudication addendum — 10 December 2026

**All 40 assays are retained for subsequent technical/design review; no assays remain held or are excluded at this assay-only boundary.** The 17 initial holds are resolved by additional private technical evidence. The original 23-retain/17-hold receipt, all original outputs and all 17 numerical flags remain preserved. This is not scientific admission, an N1 freeze, or a claim that every screen was unflagged.

## Evidence that changed the decision

The reviewer independently received the complete opaque component supplement and a separately bound raw staining addendum. All 480 component files, 48 global/method files, 120 staining files and 5 staining-global files match their pins. The component record reproduces all 40 original screen files byte for byte. Independent arithmetic exactly reproduces 160 MU/OP/BS/HC values and all 320 background coordinates; the 40 native DP frequency values also match. DP was not independently recalculated from all original loci by this reviewer.

The hybridisation flags measure absolute signal through the average of log2 High and Low green-control intensities. For every flagged assay, High, Medium and Low controls show the manufacturer-expected concentration ordering and clear separation from the measured negative-control distribution. This directly addresses the HC flag. The decision preserves the original values and uses no new ratio threshold or proximity-to-cutoff waiver.

For the three BS flags, all six channel-correct BS-I converted controls dominate their paired unconverted controls and are clearly separated from negative-control background. All four BS-II controls provide concordant converted red dominance. The exact native BS scalar summarizes absolute converted-control signal; it does not estimate conversion percentage. The component evidence supports technical retention while the flag and nonzero unconverted signals remain explicit. No exact conversion efficiency is claimed.

These interpretations use the [original MethylAid method](https://academic.oup.com/bioinformatics/article/30/23/3435/207545), the [manufacturer control table](https://support-docs.illumina.com/ARR/Inf_HD_Methylation/Content/ARR/Methylation/ControlBeadTypeIDs_fINF_mMeth.htm), the [manufacturer conversion-control definitions](https://support-docs.illumina.com/ARR/Inf_HD_Methylation/Content/ARR/Methylation/BisulfiteConversionControls_fINF_mMeth.htm), and the exact installed MethylAid 1.44.0 method bodies. This is qualitative independent assay review under the existing policy, not a universal numerical override algorithm.

## The staining-control ambiguity was tested directly

Thirteen assays have an unavailable positive staining control after native zero-to-NA conversion. The separate reader queried all four original staining-control addresses in both channels for all 40 assays, without zero replacement. All 320 addresses and Mean/SD/NBeads fields are present. Every one of the 44 zero Means corresponds exactly to a zero-bead row and explains the native NA.

Those rows are unavailable measurements. They are not imputed, called passed, or interpreted as zero fluorescence from observed beads. Every available High/background pair has the expected direction. Other functioning observed controls support the assay decisions. No new requirement that every staining bead type be observed, or automatic sample exclusion from one unavailable control, is introduced.

## Current dispositions and limits

| Initial technical class | Count | Initial decision | Updated decision |
|---|---:|---|---|
| Five native screens unflagged | 23 | Retain | Retain |
| HC flag only | 14 | Hold | Retain after independent component review; flag preserved |
| BS and HC flags | 3 | Hold | Retain after independent component review; both flags preserved |

The same opaque diagnostic export and checks were applied to all 40 assays. No 95% usable-M sample cutoff, changed threshold, source-role join, effect result or post-QC design consequence informed the decisions. The reviewer had prior source-replay knowledge and does not claim complete blinding. This is one actual independent reviewer context; the exporter/executor is separate, and an additional expert panel is not invented.

The strongest remaining alternative is subtle assay bias or partial conversion despite coherent controls. The diagnostics do not quantify that possibility or establish clinical validity. The audit retains original flags, nonzero unconverted signals and unavailable staining measurements. Existing receipt-bound post-QC design, actual M/family receiving and N1 remain the next boundaries; all sample/scientific admission and fitting flags remain false.

## Retained identities

- Original QC receipt SHA256: `717f2be14d6789434913969d270d8828fdaa3fa59a70650f258b93dfc28457d1`.
- Preserved initial adjudication SHA256: `236d82d49f90fb763f5c7a3d960f112ebb3d5d5c86c6c5d3c205c7e960f04bac`.
- Component manifest SHA256: `c246419cb5625b79d6cb5bdffd4d42a794ac7a50c57de0ffef882451982193e7`.
- Raw staining manifest SHA256: `02bc7972ddeb8bdead02c81468120303cf7176759b6bc416ef145037fa26f9d1`.
- Independent component receiving SHA256: `9384f1cb4ea53e7549b9ee378c746e018f040f0304d9ebbc19bac01f5bc300c6`.
- Independent staining receiving SHA256: `ef782478c20ed01b41e704176b04305e4c3a46a6d51e361f026691099512660b`.
- Updated private adjudication SHA256: `b86587b01bffe44e9a71ba930929679d058bc2d9c46634a453af2d556c22a65a`.
- Companion public v2 JSON SHA256: `14417864b5a450aa49fc433513c98567774a6a1fe76854b7675dc89b34209d25`.
