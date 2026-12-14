# V02 available-source catalogue, 14 December 2026

This catalogue brings the received V02 sources, later additions and remaining
gaps into one record. It covers all nine entries in the historical feasibility
register and thirteen later received source families. It does not claim an
exhaustive search of every possible venom dataset.

The [machine-readable inventory](source-inclusion.json) binds the existing
repository records and the preserved 14 December source bundle to exact hashes.
It was compiled from retained receipts; no source acquisition or scientific
analysis was repeated to restore this documentation. The
[owner determination](../v02-owner-rights-2026-12-14.json) records current-use
rights, the expanded data scope and authority to deliver this documentation.

## Material received on 14 December

| Selection | Files | Bytes |
| --- | ---: | ---: |
| Alatina external Figshare `3471425.v6` | 15 | 429,084 |
| Crotalus public source tables | 3 | 369,254 |
| Provider and bibliographic metadata | 12 | 237,533 |
| **Total** | **30** | **1,035,871** |

- **Alatina:** Original documents, trees and alignments were received. Every
  provider size and MD5 matched, with SHA-256 recorded on receipt.
- **Crotalus:** Exact re-receipt against the existing source contract. The same
  originals were already received on 13 December.
- **Metadata:** Exact Alatina/Crotalus, AVID, UQ, PRIDE and NCBI responses
  retained.

All original bytes are preserved in the private source bundle.

The Alatina pack had previously been excluded because the provider licence
fields were null. The owner's confirmation supports current V02 use; the
provider observations remain unchanged. Receipt does not validate the supplied
alignments or annotations, add an animal cohort, or select the originals for
public release.

The retained independent review checked the length, MD5 and SHA-256 of all
18 original files. The initial Alatina attempt stopped fourteen requests at an
unreviewed storage redirect. That receipt remains alongside the successful
requests, which checked the exact HTTPS storage host and file-ID path.
The source bundle also retains unsuccessful access and inventory requests.

## Earlier material remains available through its existing records

The [11 December intake][initial-intake] received 33 originals, totalling
916,021,439 bytes, across Morbakka and Alatina reference resources, Alatina
publisher supplements, the Bothrops paired-study source and Chironex supporting
data. Its [preservation receipt][initial-preservation] records immutable
publication and verified read-back. Removal of the temporary source cache after
that verification is not a failed acquisition. Those originals were not
downloaded again for this catalogue.

Later receipts cover PRIDE search outputs, the two Chironex 2015 article XMLs,
the 2018 Bothrops supplements, exact Morbakka PV/TPA versions, Crotalus
originals and molecular-reference metadata reconciliation. The inventory
identifies each family's existing record and limits. The older Bothrops
supplement-access failures and missing-export assessment are historical:
[all seven original supplements][bothrops-sources], including all three
workbooks, were subsequently received. Their existing public-release selections
remain unchanged.

## Large originals included by source reference

The retained PRIDE response contains **61 files** and exactly matches the
existing [provider projection][pride-projection]. Thirty search outputs and the
separate checksum file were already received. The other **30 instrument RAW
files and one source database**, totalling **16,037,075,105 provider-declared
bytes**, remain indexed through their exact identities, checksums and download
locations. Their bytes were not downloaded or reprocessed for this intake.
They are not missing prerequisites for the existing finite result.

NCBI RunInfo exports supply inventories for **8 runs in PRJNA494059, 5 in
PRJNA312373 and 27 in PRJNA1142048**. These are run counts, not animal counts.
All three ENA file-report requests returned HTTP 500; those failure receipts
remain alongside the successful NCBI fallback. Raw reads were not downloaded,
and exact per-file FASTQ/submitted/SRA byte totals remain unknown. RunInfo's
`size_MB` field was not converted into purported exact byte counts.

## Remaining source questions

- **AVID:** Collection DOI `10.25953/d5am-kb88`, initiative page and NCBI
  umbrella metadata received. The portal root returned HTTP 401. No exact
  newly released biological-file identity was established.
- **UQ thesis `10.14264/89cc2ac`:** DOI metadata received. The landing page
  returned HTTP 403; thesis contents and underlying-file inventory remain
  unreceived.
- **Carukia life-stage study:** The retained source assessment reports data on
  request. No public underlying-file location was established, and no contact
  was made.
- **Crotalus measurements:** Exact originals are available. Field meaning, row
  uniqueness, aggregation and missingness definitions still need source support.
- **Morbakka reference context:** The exact 702-bp paper reference, remaining
  specimen-alias/date discrepancies and historical search-ID coverage remain
  unresolved.

These limits constrain the claims that depend on them. They do not prevent
receiving an accurate source catalogue. The inventory routes clinical sources
to V01 and the VenomSeq host-response source to T06, preserving their current
ownership and receipts. It adds no clinical linkage. Optional structure
resources remain source leads without a selected consuming question.

Git contains documentation, source identities and provenance metadata. The
original-source bundle remains private. The work-package PR carries actual
review and hosted/receiving evidence; catalogue coverage and source preservation
do not establish new scientific admission or a public original-data release.

[initial-intake]: ../venomics-source-expansion-2026-12-11/v02-acquisition.json
[initial-preservation]: ../venomics-source-expansion-2026-12-11/receiving-reconciliation-2026-12-11.json
[bothrops-sources]: ../venomics-evidence-resolution-2026-12-12/bothrops/sources.json
[pride-projection]: ../venomics-curation-2026-12-11/v02/source-projections/PXD043541-files.projection.json
