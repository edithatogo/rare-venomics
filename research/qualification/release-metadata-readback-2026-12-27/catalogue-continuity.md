# How catalogue and archive checks fit together

A candidate catalogue row records what a provider listed. The reviewed
pipeline decides which inputs can enter storage. The metadata exporter
checks the resulting inventory against its source revision, release plan
and manifests. These steps use different counts.

## The catalogue refresh

The [first run][candidate] recorded 29 accessions, 114 requests, 2,532
series and assay memberships, 2,465 distinct assay accessions and 4,514
file metadata rows. Distinct assay accessions do not count independent
participants or cohorts. The [original observation][initial] was written
before final acceptance of [PR 147][pr]. It remains unchanged.

The final [candidate refresh][refreshed] and [receiving refresh][received]
both passed, as did [candidate Strict][before] and [main Strict][after].
The main merge has the same Git tree as the final candidate. The four run
listings still show job outcomes but list no downloadable artifacts. The
[historical record][report] distinguishes these outcomes from evidence
checked again on 27 December.

The [subsequent production run][frozen] recorded the same counts. The
dataset, assay and file table digests agree with the first run. The
requests and summary files have different digests. The later published
versions of all five files, the source receipt, notice and manifest match
the eight objects in the registered inventory.

The [expanded 35-accession catalogue][expanded] has a separate preservation
step. All eight verified objects, totalling 2,889,127 bytes, still agree
with its earlier immutable readback. Do not add this count to 29 or to
the 51 registered releases. These are separate checks.

## Evidence of first publication

For each [example][report], the prior plan lacked the release ID. The
merge introduced a publish-mode registration with the reviewed manifest
digest. A push to main triggered the trusted publisher. Each run passed
on its first attempt and recorded the previously missing paths, the new
Hub commit and a verified readback.

| Run | New source files | Source bytes | Paths verified on first publication |
| --- | ---: | ---: | ---: |
| [Three supplements][supplements] | 3 | 5,576,168 | 6 |
| [Two dated CPIC workbooks][cpic] | 2 | 10,873 | 5 |

Each row includes the source files, a notice, a manifest and a provenance
record. The [later run][current] matched all nine source, notice and
manifest objects in the inventory. The original publisher receipts cover
the two additional provenance records. Both runs removed the temporary
source copies after verification.

On 27 December the exporter under review checked 839 release entries and
50 generated manifests for the 51 registered inputs. One legacy release
has no generated manifest. All 1,880 negative checks failed as expected.
The core metadata passed. Seven strict BioCroissant findings remain.
This readback grants no publication permission.

## Boundaries

The publisher runs on main pushes and on the existing six-hour schedule.
Once an eligible publish-mode registration reaches protected main, the
ordinary path needs no manual dispatch. A discovery suggestion, an
unregistered approval or a reuse pin cannot authorize a new upload.
Provider failures, failed verification and source restrictions can still
block delivery.

The [acquisition plan][decision] records the original 88-member archive
15303996739. Its [retention review][original] distinguishes that ZIP from
the 102-entry replacement 16289190101. Fresh private readback of the
original remains open. The [replacement procedure][replacement] covers
two reference members and their outstanding redistribution terms. Even a
complete readback of that carrier cannot establish custody of the original.

No participant data, new scientific admission or whole-source completion
follows from any of these checks. The [orchestration decision][decision]
retains native Actions for the current workload. The [Nextflow pilot][nxf]
tests synthetic Silver inputs separately.

[candidate]: https://github.com/edithatogo/rare-venomics/actions/runs/47834809743
[initial]: ../catalogue-refresh-2026-12-07.json
[pr]: https://github.com/edithatogo/rare-venomics/pull/147
[refreshed]: https://github.com/edithatogo/rare-venomics/actions/runs/47836331521
[received]: https://github.com/edithatogo/rare-venomics/actions/runs/47843282512
[before]: https://github.com/edithatogo/rare-venomics/actions/runs/47836331598
[after]: https://github.com/edithatogo/rare-venomics/actions/runs/47843282494
[frozen]: https://github.com/edithatogo/rare-venomics/actions/runs/47859547649
[expanded]: ../catalogue-35-published-receiving-2026-12-10.json
[supplements]: https://github.com/edithatogo/rare-venomics/actions/runs/51777934994
[cpic]: https://github.com/edithatogo/rare-venomics/actions/runs/51808123291
[current]: https://github.com/edithatogo/rare-venomics/actions/runs/52106938730
[original]: ../bronze-backup-reconciliation-2026-12-19/reference-member-retention-review.json
[replacement]: ../bronze-backup-reconciliation-2026-12-19/reference-members-README.md
[decision]: ../../acquisition-orchestration-2026-12-07.md
[nxf]: ../nextflow-2026-12-26/README.md
[report]: catalogue-continuity.json
