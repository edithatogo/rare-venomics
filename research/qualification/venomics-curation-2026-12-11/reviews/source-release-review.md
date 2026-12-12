# Final independent source-release review

**Decision: accepted for the exact source-release candidate.** Manifest `faa829284cdb8ebf827429e869d35812d21d3281f16abe10f5196c7fbba79770` declares **164 objects / 411,526,609 bytes**. Every selected object was independently read in full and matched by size and SHA256. The native publisher manifest contract also passes. This is acceptance of the prepared bytes; trusted-source CI, actual publication and immutable remote readback remain separate observations.

## What is accepted

The package contains 91 reviewed static originals totalling 408,300,158 bytes and 73 metadata/snapshot objects totalling 3,226,451 bytes. The static set is unchanged: 31 PRIDE files, 59 original CEL files and one MDPI supplement ZIP. Five additional small T06 originals total 1,682,821 bytes: two CC BY 4.0 article XMLs, a PLOS companion PDF and two public archive run tables. Source-specific rights and the dataset-level license:other designation are retained.

The eAtlas aggregate remains within its reviewed public field allowlist. The byte-exact mandatory metadata is a declared object, and the full acknowledgment/disclaimer matches the release NOTICE verbatim. Event rows, narratives, individual event dates/locations and stable row fingerprints are absent from the selected public package.

The initial four full GPL metadata proposals carried submitter contact headers. The final projections remove only those complete lines: 8, 9, 10 and 10 respectively. Independent reconstruction verifies that every other byte, including the complete scientific annotation tables, is unchanged. Each projection binds both its original and derived identity. All 16 minimal BioSample rows match the original selected fields; account/contact/service fields are omitted. The Elsevier abstract response and vendor reference material remain outside the release.

## Independent qualification results

| Source | Independently reproduced evidence | Limit retained |
| --- | --- | --- |
| GSE248215 | 760 mouse-panel features; all 15,200 raw values identical; 15,200 processed values agree with the source log2-normalised sheet within 4.9981e-9; complete 200 housekeeping entries | Two controls versus 21 reported blocks; selected normalisers, original spike-ins and animal/cartridge allocation unresolved |
| GSE334138 | All 16 GEO/ENA/SRA/BioSample identities and matrix columns match; 51,826 unique feature rows; integer nonnegative counts; rational group/date design rank 4 of 6 | Exposure-control contrasts remain non-estimable after date adjustment; library accessions do not establish animal independence |
| Morbakka 2026 | Exact 48,404-byte GenBank snapshot; all eight chromosome record lengths match; one reported DNA-animal context | Voucher/date/collector conflicts; partial Chr7; current Chr8 2,083 bp versus article table 702 bp; no link to older Japanese specimens or patients |
| Australian aggregates | Final addendum preserves source-literal Y37.61, additional-diagnosis Z50 and distinct 2,173/2,292 selectors | No independent ICD reclassification, pooled denominator or inferred explanation for source residuals |

GSE248215 normalised text contains ten empty padding fields outside the 20-assay rectangle; they were verified empty before excluding them. The workbook side annotation repeats assay labels and is not extra measurement data. Agreement of the processed export with log2(raw) plus an assay-specific offset does not reconstruct the original normalisation procedure. The algebraically estimable C12-minus-C6 library contrast in GSE334138 is still not admitted as an animal-level effect.

## Version and publication boundaries

The original 12,878-byte dataset card is an exact prefix of the proposed replacement, and its previous size/hash guards the update. The reviewed runner, publisher, verifier and test files remain at the exact bytes in their separate independent reviews. Historical baseline and first-results freeze identities remain unchanged. This final review stays outside the manifest it binds so that no circular hash is created.

No unresolved source identity, disclosure or distribution block remains for the exact selected package. This does not mean every research question is analysis-ready. The original 2017 workbook, accepted five-animal abundance table, captive Control definition, mouse donor/animal/batch details and several version/protocol discrepancies remain outstanding. The GSE92866 scientific consumer and its eventual results have separate reviews.

No biological effects, sequence functional analyses, source-custodian messages, new source expansion or Hub writes were performed for this review. Supporting machine-readable evidence records all selected hashes, projection reconstructions, primary-source identities and the source-table/design checks.

## Key reviewed files

| File | SHA256 |
| --- | --- |
| research/releases/2026-12-11-venomics-curation/manifest.json | `faa829284cdb8ebf827429e869d35812d21d3281f16abe10f5196c7fbba79770` |
| research/releases/2026-12-11-venomics-curation/NOTICE.md | `cf7fb7f31b84973fec00f09d2fa7578d49a59987a66938711fb625bfb08b148a` |
| research/releases/2026-12-11-venomics-curation/packaging.json | `d89229731588340769f19e9d4f09a543d8b3e7c3cdb760baa315c618f8eb235c` |
| research/releases/2026-12-11-venomics-curation/dataset-card.md | `18b00bc27a0aecb73c39e2cdcaff2d6d21b29a20eb88c8fbf1e7de7f8e6839ee` |
| research/qualification/venomics-curation-2026-12-11/README.md | `e46487ec13bd801dd2b2d0d155d38b3489af24216f4ebfb65060a9cf38e3da33` |
| research/qualification/venomics-curation-2026-12-11/v01/administrative-unit-addendum.md | `fc778f803edad1ede29718519672b8773bcfcb2017cd89939d350d69669b1340` |
| research/qualification/venomics-curation-2026-12-11/t06/README.md | `f50e58285dafb6115c438665a49ba9be28a8122a81f99aa5537192cb4d4ddf7b` |
