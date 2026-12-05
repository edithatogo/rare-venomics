# T01.09b — free-hosted historical platform reference census (candidate)

5 December 2026; candidate base `05d0c58c8ebabe56051e5ede3cef690876df7d02`. This is a bounded
reference-only technical check supporting T02/T03, not scientific
cohort admission. The owner has directed hosted-first execution.
[PR #96](https://github.com/edithatogo/rare-venomics/pull/96) owns the
general route-policy reconciliation; its current-base acceptance is
separate. Preserve the existing T06 deferral and V01 source/admission
holds.

## Source disposition and actual scope

Use the already reviewed
[historical HM450/EPIC v1 reference pins](t01-hm450-epic-reference-preflight-2026-11-30.json)
and existing comparator in
[qualify_preprocessing.py](../../scripts/qualify_preprocessing.py).
The pinned provider
[README](https://github.com/zhou-lab/InfiniumAnnotation/blob/678acbeddfb746c1ddfa24c5c1ca9f5197a61ee2/README.md)
was re-read on 5 December: the author explicitly makes array
annotation tables available for download and describes their use
in analysis, checksum binding, version and positional join semantics.
HM450 v1.2 and EPIC v1 B5 are the declared platforms. Cite
[Zhou, Laird and Shen, DOI 10.1093/nar/gkw967](https://doi.org/10.1093/nar/gkw967).
This provides an affirmative basis for this limited reference-table
technical use; the lack of an explicit separate archive redistribution
licence remains recorded. No raw reference rehosting or redistribution
is proposed or inferred. The exact native HM450 historical comparisons
already received under #55 are retained.

The first native EPIC alternative is the same established sesameData
family, not a new backend. Bioconductor release 3.22 source revision
[`851657bc328e6c640fde671b4f7446586ef882c5`](https://github.com/bioc/sesameData/tree/851657bc328e6c640fde671b4f7446586ef882c5)
declares sesameData 1.28.0, Artistic-2.0, and its
[manifest accessor](https://github.com/bioc/sesameData/blob/851657bc328e6c640fde671b4f7446586ef882c5/R/sesameData_getManifestGRanges.R)
supports HM450 and EPIC hg38 through their address objects. That is a
future independent native-reference comparison, not the actual historical
file census. Package licence does not silently relicense separate archives.
The [Bioconductor EPIC B4 hg19 annotation](https://bioconductor.org/packages/release/data/annotation/html/IlluminaHumanMethylationEPICanno.ilm10b4.hg19.html)
is another licensed package route, but is a different build/manifest;
do not substitute hg19/B4 or EPICv2 for pinned hg38/B5.

## Execution candidate

[Dedicated reference-only workflow](../../.github/workflows/historical-platform-reference.yml)
uses standard Ubuntu 24.04, existing pinned uv setup, Python 3.15.2,
stdlib and the existing comparator. It does not repeat native R,
IDAT, enrichment or model tests; triggers are restricted to this
workflow, its pin and consumer paths, with same-repository PRs or
main-only push/manual runs. Existing strict/privacy/dependency/provider
gates remain unchanged. Only four specified public ordering/coordinate
files are fetched, with source revision and URL checks, per-file bounded
read, exact length and SHA-256 checks before parsing; the comparator
validates companion schema, row count, canonical CpG identity and
anchor dispositions. Verify conservation of all common and
platform-specific denominators. Temporary inputs are removed. Only
the aggregate JSON receipt is uploaded; no raw reference file,
patient/assay data, model weights, credentials, molecular-source or
publication workflow changes. Record actual code revision, contract
hash, four actual file hashes, observed available memory, disk,
affinity, elapsed time and process peak RSS. Retain a failed receipt
when the reference execution fails.

## Local preflight and outstanding evidence

Development-container Python 3.13.5: YAML parsed, inline Python
compiled, orchestration fixture exercised a successful four-input
case and six rejection cases (wrong URL, wrong byte size, tampered
bytes, redirect, reference revision, inconsistent counts) with a
mocked network and comparator. Temporary inputs removed, only
receipt persisted. This is a test of orchestration, not an independent
native or full-size comparator run. Exact locally checked workflow
Git blob `952cb2b21ac1c0ab78589ca72212d99691c5f46a`.
No source bytes or actual hosted census have yet been received in
this candidate. Actual hosted reference job and full strict/hook,
privacy/dependency/provider, independent review and receiving-main
evidence are required. Record observed resource use and all
reference counts without choosing a convenient common feature set.

The historical crosswalk alone does not establish probe equivalence,
native EPIC mask coverage, transcript mapping, patient independence,
cohort QC or a scientific estimand. T01.09b remains open; no N1
freeze or human-data analysis. After receiving the actual census,
compare with the qualified native HM450 reference and separately
qualify the necessary native EPIC annotation/masks before any
common-feature family is admitted. No new statistical or model runtime.
