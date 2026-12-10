# Selected40 component adjudication and post-QC design

10 December 2026, Australia/Brisbane. The independent assay-only addendum
retains all 40 selected assays for the subsequent analytical stages. It
excludes none and leaves no assay on hold. This is a technical disposition,
not scientific admission or N1 freeze. The companion
[aggregate receipt](t01-selected40-component-adjudication-2026-12-10.json)
binds the complete private decisions and the separately executed design.

## What changed from the initial decision

The initial 23 retain / 17 hold / 0 exclude result remains preserved. The
new decision uses the separately retained all-assay component supplement,
without modifying the five screening thresholds, their flags or the native
measurement filtering. All 17 original flags remain visible: 14
hybridization-only and three hybridization plus conversion flags.

One independent agent context reviewed the actual control components before
consulting per-assay source roles, covariates, design consequences or disease
effects. The global 40-assay programme was known; complete programme blinding
and independent human specialist review are not claimed. The reviewer checked
80 original channel hashes, 280 original output hashes and 480 supplement
files, then independently replayed all 40 native serialized snapshots.

The graded hybridization controls retain their expected concentration
ordering and discriminate signal from the same assay's negative controls.
The matched converted/unconverted BS-I controls and the orthogonal BS-II
controls preserve their manufacturer-defined channel responses. Extension
and nonpolymorphic controls provide additional channel-specific evidence.
These observations resolve the flagged alternatives at the assay-review
boundary. No new numerical override or comparison with useful cohort sizes
was selected, and the rejected 95% combined-valid-M sample rule was not used.

The review also identified 22 missing staining-control rows across 14 assays.
Direct receiving of all 44 original channel cells found the addresses present
with zero beads, mean and SD; native MethylAid converts zero means to missing
values. This explains the missing exports without certifying staining as
passed. Lower absolute amplitudes and incomplete staining evidence remain
measurement-precision limitations. These controls do not quantify residual
conversion error at every genomic site or establish equal precision.

Interpretation uses the [Illumina assay guide, pages 95 and 99–101][illumina]
and [MethylAid vignette, section 7.1][methylaid]. The exact private review
retains the strongest alternative explanation and per-assay reasoning.

## Separate post-QC design execution

The component decisions were frozen before the integration context joined
them to the selected source manifest. Python 3.15.2 then executed the exact
PR #195 design code, with rational rank checks and unchanged factor coding.
All three declared models are full rank in both studies and have at least
five residual degrees of freedom. No outcome was fitted.

| Study and model | Assays | Rank | Residual df | LOO estimable |
| --- | ---: | ---: | ---: | ---: |
| Discovery, sex/chip | 22 | 7 | 15 | 22/22 |
| Discovery, plus row | 22 | 12 | 10 | 22/22 |
| Discovery, plus row/column | 22 | 13 | 9 | 22/22 |
| Replication, sex/chip | 18 | 6 | 12 | 18/18 |
| Replication, plus row | 18 | 11 | 7 | 17/18 |
| Replication, plus row/column | 18 | 12 | 6 | 17/18 |

Discovery retains 11 source-defined cases and 11 native controls; replication
retains nine and nine. The replication position sensitivities lose case
estimability on one leave-one-assay-out deletion. Preserve that fragility;
do not select a convenient model after examining effects. Feature-specific
missingness must still satisfy the fixed-column rank and residual-df rules.

## Independence and next receiving boundary

The [received source review](t01-cohort-resolution-2026-12-08.md) supports
distinct source recruitment with no known overlap. Selected parental controls
are excluded. Actual raw receiving found no duplicated selected channels or
channel pairs. These are affirmative source and assay facts; genetic
relatedness and direct person-level overlap remain unverified. The permitted
claim remains a qualified comparison of independently recruited source
cohorts, without inventing participant or specimen identifiers.

The next stage binds these unchanged decisions and the post-QC receipt to
complete private M/design files. Production qualification, the prospective
N1 review and explicit admission remain separate. No disease effects were
used to decide any of the dispositions recorded here.

[illumina]: https://support.illumina.com/content/dam/illumina-support/documents/documentation/chemistry_documentation/infinium_assays/infinium_hd_methylation/infinium-methylation-assay-reference-guide-15019519-07.pdf
[methylaid]: https://bioconductor.org/packages/release/bioc/vignettes/MethylAid/inst/doc/MethylAid.pdf
