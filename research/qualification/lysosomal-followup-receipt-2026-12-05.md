# T01.01b follow-up qualification — 5 December 2026

Stacked [PR #105](https://github.com/edithatogo/rare-venomics/pull/105), parent #103. The observed exact candidate is `91ab04eed785d7de500558d0c43fde59cbfe8176`; both jobs in [run 47513592249](https://github.com/edithatogo/rare-venomics/actions/runs/47513592249) succeeded. No scientific admission or participant-level acquisition.

## Methylation candidate review

Artifact 15929902158; ZIP SHA-256 `90c697a2723f857951fc37055c10431a44e4654040433aaa9f2bc2213c747626`; JSON SHA-256 `5afca6922f24e466dd03ecb76d28c0f734f21a66014a80af33f5ef90943a43c7`. Independently inspected. All 85 prior human-labelled methylation candidates returned study-level titles, platform/assay and taxonomy metadata. All 85 have a disposition in [the title-review ledger](../registries/lysosomal-geo-title-review-2026-12-05.json): 12 possible comparator leads, 72 without primary LSD indication in the reviewed title, one held generic neurodevelopmental title (GSE157908). No eligible primary LSD methylome established. This is title triage plus the earlier primary summary disease-name screen, not full-text independent adjudication or proof of absence. GSE184494 (colorectal cancer), GSE208704 (IVF/IVM neonatal tissues) and GSE128801 (DNMT3A-associated Tatton-Brown-Rahman syndrome) were further checked on the respective primary GEO pages. The latter is a primary epigenetic comparator, not a primary LSD cohort; family relatedness remains unqualified.

22/24 non-GEO identities were received directly (16 PMC article titles, four ArrayExpress project titles, one EGA study and one PRIDE project). Two remaining (MTBLS12325, PRJNA1245299) linked through the publications/source records documented in [non-GEO screening](lysosomal-non-geo-screen-2026-12-05.md); no direct file-level receipt for those two. E-MTAB-10654 primary title confirms extramedullary multiple myeloma patient-derived xenograft methylome, not primary LSD. E-MTAB-1822/1823 titles confirm mouse neural progenitor/ESC gene expression and SNP array respectively; do not conflate NPC (neural progenitor cells) with Niemann–Pick C or count SNP array as methylation. E-MTAB-10001 yeast ChIP-seq, EGAS00001003408 EBV/nasopharyngeal carcinoma, PXD009062 honeybee proteome. Preserve source-qualified identities and literature relationships.

### Literature leads and assay distinctions

| Source | Interpretation |
| --- | --- |
| [PMC9519376](https://pmc.ncbi.nlm.nih.gov/articles/PMC9519376/) | Shen Fabry EPIC/cell-model multiomics, author request, already recorded; literature mirror not another dataset. |
| [PMC12564460](https://pmc.ncbi.nlm.nih.gov/articles/PMC12564460/) | Fabry epigenetic review, not independent cohort. |
| [PMC6661284](https://pmc.ncbi.nlm.nih.gov/articles/PMC6661284/) | 36 heterozygous Fabry females, targeted GLA methylation-sensitive restriction assay, biochemical and severity association. Not genome-wide. Published tables do not confer permission to republish donor rows. |
| [PMC9482401](https://pmc.ncbi.nlm.nih.gov/articles/PMC9482401/) | 95 women with GLA variants and 50 related men; tissue-specific X-inactivation using androgen receptor methylation. Includes uncertain variants and related participants; not a genome-wide methylome. |
| [PMC9326966](https://pmc.ncbi.nlm.nih.gov/articles/PMC9326966/) | Fabry family bidirectional GLA/HNRNPH2 promoter methylation and expression, author-request data, not genome-wide. |
| [PMC10874391](https://pmc.ncbi.nlm.nih.gov/articles/PMC10874391/) | MPS IIIB/IVA global 5mC and histone marks in cultured fibroblasts; other underlying data author request. Public linked [Mendeley v1 record](https://doi.org/10.17632/jwk7rg9s7f.1) is a CC BY 4.0 targeted NAGLU/GALNS qPCR workbook (one control and two cell lines per affected subtype, technical replicates not independent donors), not an RNA-seq or CpG methylome. File bytes not acquired. |
| [PMC12408635](https://pmc.ncbi.nlm.nih.gov/articles/PMC12408635/) | Cystinosis mouse kidney methylation, same source linkage as GSE293586/PRJNA1245299. |

Remaining nine PMC literature titles are not primary LSD methylome evidence on title review (breast cancer lysosome biology, AAV nonhuman primates, MPS VI diagnostic case, glucocerebrosidase modulators, PTSD, chromatin mechanism, circadian methionine metabolism, rice and AML). Retain them as contextual leads rather than independent datasets. Do not claim open genome-wide methylome on the basis of targeted assays.

### Morquio diagnostic

Exact R3, disease-name-only, and human-filtered Morquio queries each returned provider errors in phrasesnotfound and fieldsnotfound categories. Preserve as held, not zero. Three alternative MPS IVA/GALNS/GLB1 methylation queries returned valid zero counts. A versioned R4 can incorporate these verified alternatives while retaining the earlier failed query's coverage limitation. No broader search completeness or absence inference.

## Additional actual file-byte checks

Artifact 15929802734; ZIP SHA-256 `8dabb1d71bc161c74b3ac51b4b12a6fdc6169d09f7f3cbf51a9d4d7932ae6cbb`; JSON SHA-256 `c8045339a0da1a7652d460531945615c2f7cfbf90360319e7f49a1edf0e3dd84`. Exact two record identities and explicit CC BY 4.0 verified, all 12 source MD5 values matched, file size and XLSX container checks passed. Actual retrieved bytes 60,053,401; combined with previous distinct 17,159,382-byte S2 workbook, 13 files / 77,212,783 bytes. Ephemeral transfer; preserve receipts, no mirroring, no clinical donor cohort.

| Zenodo record | Exact file | Bytes | Independent SHA-256 |
| --- | --- | ---: | --- |
| 13905094 | Table S1 - KO_MiSeq.xlsx | 16580 | `0e04c108b1c5e35775fbfe402e7288d511ed7417a77e706bdc682b142d18c2eb` |
| 13905094 | Table S3_CrossOme_Cluster_Signatures.xlsx | 69325 | `de5e037132f12f5c60794d7544452fcd30f24263d0edf5b52a76b51da21eecd4` |
| 13905094 | Table S4_nMOST-4KO.xlsx | 5883857 | `06b9535f9217cc85c231dce310ac88429fbe802f0a94c4d5d6fd0b9ac0b34f15` |
| 13905094 | Table S5_TMTproteomics_Ctrl-NPC2_GluGalFAC.xlsx | 14957641 | `de46b8367ff2b632b8390ee1195064d2bdf9189443ed2d2a070ad9e2740cf054` |
| 13905094 | Table S6 - iN_neurogenesis_nDIA_LFQ.xlsx | 8083483 | `abf5f5f4b4ec946ccfb28b5e67449c684a463a26cebed74987792b8a37d5adec` |
| 17296003 | Dataset S1.xlsx | 419706 | `68daea7ea0a4d54f48cc76ba05e9070953b9dd4684cd311702be2e1c8cf5086c` |
| 17296003 | Dataset S2.xlsx | 6969319 | `89797a251039f7f560196847702208d1b26209f88ef5b0419a874eb91bccf32d` |
| 17296003 | Dataset S3.xlsx | 4907902 | `2e18ee90bdd3b48c5176e1eb20ac318f0fe21dc9c06fa36b54eb4d4913fafc99` |
| 17296003 | Dataset S4.xlsx | 17781798 | `b024865c5dfca3248f1924ab64e91bad64c76d0cbaefd91cc734ebc19b15497c` |
| 17296003 | Dataset S5.xlsx | 709873 | `9afc335e38e24476d55314808ba2060032d96d48ab6ca92012707ed9e9d71129` |
| 17296003 | Dataset S6.xlsx | 223843 | `a952016b0ab3b9c4e69307f7c3c410132614156b5addaa1a8e921b78e8d0ccda` |
| 17296003 | Key Resource Table.xlsx | 30074 | `a72b2d90206dd95384dedfc56a66005ad44b77089bceccb8cf53813ca2a63711` |

Version-specific [13905094 v0.1](https://zenodo.org/records/13905094) and [17296003 v2](https://zenodo.org/records/17296003), Kraus et al., engineered lysosomal disease models. These are selected processed workbooks, not all files in either record. No worksheet contents, biological independence, molecular eligibility or numeric analysis admitted. Apply record-specific attribution and reuse terms on any subsequent retention; human-level data remain outside public hosted acquisition pending approved route.

Next: resolve GSE157908 and relevant comparator provenance; integrate Mendeley Data as supplementary research discovery (metadata only pending source policy); verify full approved file inventories and use existing source/admission contracts. Parent #103 still has held R3 search; preserve all evidence and qualify the versioned correction through existing gates. No approval, security, or publication promotion inferred.

## Subsequent source reconciliation

The [machine-readable combined byte receipt](lysosomal-engineered-workbook-byte-receipt-2026-12-05.json) preserves the 13 distinct observed files and exact source checksums. The generic GSE157908 title has since been resolved via [Steg et al., 2021](https://doi.org/10.1186/s13041-021-00810-w): developmental fetal-brain methylation, not primary lysosomal disease, with possible overlap with GSE58885. The ledger now retains 13 comparator leads and 72 records without primary LSD indication; all remain scientifically held. The primary paper's link resolves the study category, not individual specimen independence.

The [published neuronal toolkit study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13342943/) also identifies raw neuronal proteomics MSV000099237, HeLa LysoIP PXD067219, lipidomics ST004217 (10.21228/M8Z556), cryo-ET EMD-55210/55211, and Cellosaurus identifiers in the Key Resource Table. Record these as linked experiments, not independent cohorts. Cell lines themselves require material transfer agreements. [Zenodo v4 (19193703, 11 May 2026)](https://zenodo.org/records/19193703) supersedes the verified v2 (17296003); do not silently replace verified bytes or promote newer record files without version/file comparison. Prefer version-aware qualification for the published analysis. Raw data rights, exact source identities, and actual bytes of these additional records remain unverified.
