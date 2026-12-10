# Initial selected40 assay-only adjudication — 10 December 2026

**Actual independent review is complete: 23 retain for subsequent technical/design review, 17 hold, 0 exclude.** This is the initial decision against the completed seven-file outputs. No sample or scientific admission, disease-effect fitting, or N1 freeze follows.

## What was received

One independent agent context, `/root/design_review`, reviewed the actual outputs using the prospective 8 December rules. All 40 assays, all 200 copied metadata files, and all 16,358,640 named probe rows passed full receiving. The review consumed all 40 gzip trailers/CRC, checked file hashes before and after reading, exact 408,966-probe denominators, native reference and package identities, finite/NA values, masks and complete exclusion-reason accounting. Every finite M exactly matched independent recomputation. The source directory is preserved, not an enforced immutable snapshot; before/after hashes make that limit explicit.

The separate execution owner supplied a hashed opaque subset tying the final run to the selected manifest, two pinned originals, 80 CRC-checked channels and exact producer/runtime identities. That provenance work is distinguished from this reviewer's independent output receiving; no independent raw-archive rerun is claimed.

## Decisions under the retained policy

| Technical class | Count | Initial disposition |
|---|---:|---|
| All five native screens unflagged | 23 | Retain for subsequent technical/design review |
| Hybridization flag only | 14 | Hold |
| Bisulfite-conversion and hybridization flags | 3 | Hold |
| Excluded | 0 | No confirmed exclusion basis in the retained evidence |

The retained thresholds remain MU>10.5, OP>11.75, BS>12.75, HC>13.25 and DP>0.95; equality flags. DP has its native detection-P denominator and is distinct from SeSAMe pOOBAH. No 95% combined usable-M sample criterion, threshold relaxation, phenotype comparison or design-driven selection was applied.

All 17 flagged assays remain held because the original producer did not serialize the component control intensities. A screening flag alone does not establish the previously agreed exclusion rationale. Passing detection or usable-M does not demonstrate that a flagged conversion or hybridization control is sound. The private decision record gives a reason and exact screen/output binding for every opaque key.

## Concrete remaining diagnostic

A separate private supplement can preserve the complete native red/green control table, canonical control identities, hybridization High/Medium/Low signals, BS-I converted/unconverted components, BS-II channel controls, negative controls, native transformed coordinates and exact reproduction of the original screens. Apply it identically to all 40 opaque keys with the same pinned runtime, original addresses and singleton-axis repair, without source/covariate joins. This can test component/axis or aggregation errors, concentration-response collapse and conversion-specific failure. It introduces no new threshold and does not promise a waiver. Any revised disposition requires the actual supplement and a separately retained addendum; this initial receipt remains intact.

The control definitions come from the [original MethylAid method](https://academic.oup.com/bioinformatics/article/30/23/3435/207545), the [Illumina control table](https://support-docs.illumina.com/ARR/Inf_HD_Methylation/Content/ARR/Methylation/ControlBeadTypeIDs_fINF_mMeth.htm), and the [Illumina bisulfite-control interpretation](https://support-docs.illumina.com/ARR/Inf_HD_Methylation/Content/ARR/Methylation/BisulfiteConversionControls_fINF_mMeth.htm). These references are used to interpret components, not to select a new numerical cutoff after observing results.

## Independence and adversarial review

This is one actual independent reviewer context covering assay science/bioinformatics, with within-context evidence challenges; no additional independent expert panel is invented. The reviewer previously reconstructed the source manifest and therefore does not claim full blinding. During this adjudication the reviewer used opaque technical evidence without source, disease role, age/sex/chip, effect or post-QC design joins.

The review challenged automatic retention from strong detection, automatic exclusion from a flag, accepting exit status without complete receiving, and overstated blinding/provenance independence. The first two claims are unsupported and produce the 17 holds; complete receiving passed and supports the 23 technical retentions. The strongest remaining alternative is technically intact control responses at lower absolute signal versus real control failure. That distinction requires the component supplement.

Clinical/biological novelty, disease effects, multiplicity and journal-fit judgments are not applicable to this technical receipt. Existing downstream design, full feature family and N1 requirements remain. No new routine human or institutional approval has been added.

## Exact retained identities

- Final QC receipt SHA256: `717f2be14d6789434913969d270d8828fdaa3fa59a70650f258b93dfc28457d1`.
- Opaque packet SHA256: `7a2ce60058307c1d7e1150dd181aaaa8c9980383efa5297273d83984536dd246`.
- Execution-binding subset SHA256: `293d0865af4238f05edf1955a40496df724ab1ff4762884e51ca8307bb869c1e`.
- Independent full-output receiving SHA256: `692049cccd85c52e87cb8e0f9784d19afbf737afbbffe8d6dc78a1b7ca8b7dcb`.
- Private initial adjudication SHA256: `236d82d49f90fb763f5c7a3d960f112ebb3d5d5c86c6c5d3c205c7e960f04bac`.
- Private detailed findings SHA256: `6575d05578c3027a21b68167a2e4e323c996ba9c3f6bb9cc2eb9e5a41b76bc6d`.
- Companion public v2 JSON SHA256: `7806265036aeede497a9ecd5f1433af87f6f5e7ab673afa4f4e0267a58aae2b0`.
