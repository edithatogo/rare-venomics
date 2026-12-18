# Envenomation omics source intake, 18 December 2026

This release catalogues all 18 individually identifiable records in the
owner-supplied inventory and preserves two newly recovered, unchanged
blister-fluid protein-table supplements. It references three existing Hub
files for urinary proteomics and ex-vivo skin RNA-seq. Fourteen other records
are source-linked metadata only. This is a bounded intake, not an exhaustive
inventory or analytical admission.

## Use the inventory

- [sources.json](sources.json) contains primary evidence, study classification,
  accessions, rights, source locators and archive dispositions.
- [sources.csv](sources.csv) provides the same 18 source identities in a compact
  table for filtering.
- [acquisition.json](acquisition.json) binds the two original ZIPs and their
  contained workbooks to observed sizes and SHA-256 values.
- [NOTICE.md](NOTICE.md) retains attribution and source-specific rights.
- [manifest.json](manifest.json) selects the complete publication payload.

Filter `human_clinical_source=true` for the three clinical cohorts. This flag
describes the source population; it does not assert analysis eligibility.
Every record retains `analysis_admitted=false` for this preservation-only
increment. `cohort_class` separates clinical, ex-vivo, animal host response,
venom, venom apparatus, antivenom product and non-envenomation pharmacology.

## Newly selected original data

| Source | Published material | Patients | ZIP bytes |
| --- | --- | ---: | ---: |
| PMC6563188 / Toxins 2019 | Indian blister-fluid protein table | 6 | 92,224 |
| PMC8618272 / Toxins 2021 | Blister-fluid protein table (Brazil) | 5 | 62,439 |

Both original ZIPs are CC BY 4.0 and contain one workbook. The 2021 comparator
is serum, not matched healthy blister fluid. Source URLs, full article
citations, exact hashes and limitations remain in the inventory and notice.
Only these two exact versioned PMC HTTPS URLs are added to the existing
publisher allowlist; redirects, adjacent files and changed URLs remain
rejected.

## Corrections to the submitted inventory

- The urinary study explicitly deposits raw data as **PXD041548**. Its
  published design has 10 AKI patients, 10 non-AKI patients and 10 healthy
  controls. Sixty RAW files are technical assays, not 60 independent people.
  The two processed supplements are already archived; the existing separate
  SEARCH-file source-selection/disclosure hold is unchanged.
- The HypoSkin study identifies **PRJNA855360 / SRP384752** and is ex-vivo
  human tissue. The supplement is already archived. Its two reported donors
  do not resolve the donor-to-run mapping of the 25 deposited RNA runs.
- **MTBLS9306** is mouse-plasma pharmacology for chemically induced thrombosis,
  not human clinical envenomation.
- **PXD040300** measures envenomed mouse muscle; the snake-derived inhibitor
  is an intervention, not the assayed host specimen.
- **PXD066016** is bumblebee venom-sac proteomics; **PXD057613** is
  horse-derived antivenom-product proteomics; **PXD073641** is
  cobra-venom proteomics.
- The mouse-plasma study **PMC9503785** reports **MSV000089455**.
- The truncated iProX record resolves to **IPX0018067000**. The publisher's
  `PXD:` label does not turn that IPX identifier into a PXD accession.
- **PXD056368** also links companion metabolomics **MTBLS11304**; these are
  two modalities of one study, not separate patient cohorts.

Each statement is linked to its primary evidence in `sources.json`. Missing
raw-file licences and file-level checks remain explicit. The 2011 ACS study
has a bibliographic record only; its paywalled article is not mirrored.

## Receiving boundary

The existing GitHub `publish-hf.yml` hosted pipeline publishes this reviewed
manifest to `edithatogo/rare-omics-atlas` after exact-current-main Strict CI.
This release has no scientific consumer and does not change milestone status,
frozen analyses or other source selections. Its generated provenance identifies
the actual GitHub source commit and immutable publication receipt.

The inventory records the selection-time state. For the final publication
status, use the workflow receipt and immutable Hub revision rather than changing
these frozen source records after publication.
