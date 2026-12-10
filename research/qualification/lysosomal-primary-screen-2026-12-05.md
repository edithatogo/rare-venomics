# T01.01b primary-source screening

First engineered-model byte qualification — 5 December 2026.

Scope: continued source qualification in
[PR #103](https://github.com/edithatogo/rare-venomics/pull/103),
not scientific admission, N1 or an exhaustive review. Exact observed candidate
revision `3708088b8c92a789ef6d271f2ef4df8ec4945224`. User approval for data
qualification is recorded in the prior receipt; source-specific rights and
institutional scope remain independent. No patient-level data transferred.

## R3 search receipt

[Run
47503142643](https://github.com/edithatogo/rare-venomics/actions/runs/47503142643),
artifact 15925885731. ZIP SHA-256
`32b726925765d770025f4d3e6363bb0554ddfd15df72024c7aeff0ddd72119d5`; JSON SHA-256
`86b474786358ba16d430e3b487a66da26165fefa94f64ebd592af5987991ff50`. 25/25
declared-file checks and 37/38 search pages verified; zero capped pages, 134
distinct GEO and 109 OmicsDI identities. Sanfilippo query now verified; Morquio
query remains held (HTTP 200, ValueError, response SHA-256
`06b7c09ce494e6373b7ab3b8e7dbe00a376ebaf3a0627728a4774bfe8a410b61`), not a
verified zero-result search. Preserve R1 and R2 query manifests and prior failed
receipts. The source job exited 2 as designed. No broader search completeness
claim.

## Primary GEO lookup

[Run
47503142641](https://github.com/edithatogo/rare-venomics/actions/runs/47503142641),
job 145621440226, success; artifact 15925980947. ZIP SHA-256
`20e96eee67c8b387b32909dda71fa92f8f0c92f710203429ed08a11a55c8a68c`; JSON SHA-256
`9b4605b88c06c59bccd28350bc9130d6272894fa225cfb14f957ec34373908c5`. All 218
unique GSE lookup candidates resolved via exact accession ESearch/ESummary
identity checks, including provisionally mapped E-GEOD accessions. This is not
proof of biological identity across aliases. Declared methylation profiling:
89/218; 85 have a human (sole or mixed) species label. Overall species labels:
166 human-only, 17 human mixed, 35 nonhuman. No human methylation record matched
the narrow disease-name title/summary heuristic; 85 require manual methylation
context review and 133 require other/unknown review. Do not automatically
exclude on lexical absence, infer clinical diagnosis, or equate retrieval
identities with independent cohorts. The controlled lexical screen is not a
complete disease assessment or scientific eligibility determination. The 24
remaining non-GEO identities still need direct source qualification, including
the 16 literature records, 4 E-MTAB records and
EGA/PRIDE/MetaboLights/BioProject leads. No open primary clinical lysosomal
methylome has been established by this step.

## First actual source byte verification

[Run
47503142641](https://github.com/edithatogo/rare-venomics/actions/runs/47503142641),
job 145621440106, success. Artifact 15924579847 receipt only. ZIP SHA-256
`f4965e591411cda5242230877092f0239fae269371601e0e8d4506bd455ed344`; JSON SHA-256
`d3d26ed95ed4d89e1da28eb2a27628c17b56f6304990843334048c57187d1bc0`.

1. Field: Source

   Observed: [Zenodo 13905094 v0.1](https://doi.org/10.5281/zenodo.13905094),
   Kraus et al.

2. Field: Exact file

   Observed: Table S2_nMOST-LSD_proteome-lipidome.xlsx

3. Field: Material

   Observed: Processed proteome/lipidome of engineered HeLa LSD mutants, not
   clinical donor cohort

4. Field: Licence

   Observed: Explicit dataset-level CC BY 4.0 confirmed via record API

5. Field: Source metadata SHA-256

   Observed: `0fc802a3b9f1fb8ee85bd8d5ce843249586039a093ed95272219eee6bd8a56e1`

6. Field: Source-declared and observed bytes

   Observed: 17,159,382

7. Field: Source MD5 (matched)

   Observed: `5447ee5c1a453eb9943d6711e8dacb36`

8. Field: Independent SHA-256

   Observed: `30fc089247f8c03004e0b2ac1f07e2790b6f92f1ba127ae3800a15451ef606de`

9. Field: Container

   Observed: XLSX structural entry check passed

10. Field: Transfer/hosting

    Observed: Ephemeral hosted verification; receipt only; not mirrored or
    redistributed

This is actual retrieval and integrity verification of one non-clinical
processed file. No worksheet contents, donor/sample identities, QC, numerical
properties, or scientific contrasts have been validated. Pin the exact
record/version and retain attribution on any reuse; newer Zenodo versions do not
silently replace this one. CLN3 patient specimens and other human-level files
remain outside public hosted acquisition until their applicable approved route
is established.

## Remaining

Receive strict native-hook and current-base CI; manual review 85 human-labelled
methylation records, 24 other source identities and any relevant additional
versioned discovery records; resolve Morquio search failure with explicit
source-error diagnostics and disease synonyms; verify full rights and exact file
manifests individually; continue eligible engineered model files and use
appropriate approved storage for patient-level material. Record actual corpus
admission and pre-analysis N1 separately. Audit-mode runner monitoring is not
network-level egress enforcement; fixed HTTPS endpoints, no proxy or redirect,
no secret input and minimized receipt content were the bounded controls here.
