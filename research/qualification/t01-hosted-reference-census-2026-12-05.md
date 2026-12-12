# T01.09b — free-hosted historical platform reference census (candidate)

5 December 2026; candidate base `05d0c58c8ebabe56051e5ede3cef690876df7d02`. This
is a bounded
reference-only technical check supporting T02/T03, not scientific
cohort admission. The owner has directed hosted-first execution.
[PR #96](https://github.com/edithatogo/rare-venomics/pull/96) owns the
general route-policy reconciliation; its current-base acceptance is
separate. Preserve the existing T06 deferral and V01 source/admission
holds.

## Source disposition and actual scope

Use the already reviewed
[historical HM450/EPIC v1 reference
pins](t01-hm450-epic-reference-preflight-2026-11-30.json)
and existing comparator in
[qualify_preprocessing.py](../../scripts/qualify_preprocessing.py).
The pinned provider
[README](https://github.com/zhou-lab/InfiniumAnnotation/blob/678acbeddfb746c1ddfa24c5c1ca9f5197a61ee2/README.md)
was re-read on 5 December: the author explicitly makes array
annotation tables available for download and describes their use
in analysis, checksum binding, version and positional join semantics.
HM450 v1.2 and EPIC v1 B5 are the declared platforms. Cite
[Zhou, Laird and Shen, DOI
10.1093/nar/gkw967](https://doi.org/10.1093/nar/gkw967).
This provides an affirmative basis for this limited reference-table
technical use; the lack of an explicit separate archive redistribution
licence remains recorded. No raw reference rehosting or redistribution
is proposed or inferred. The exact native HM450 historical comparisons
already received under #55 are retained.

The first native EPIC alternative is the same established sesameData
family, not a new backend. Bioconductor release 3.22 source revision
[`851657bc328e6c640fde671b4f7446586ef882c5`](https://github.com/bioc/sesameData/tree/851657bc328e6c640fde671b4f7446586ef882c5)
declares sesameData 1.28.0, Artistic-2.0, and its
[manifest
accessor](https://github.com/bioc/sesameData/blob/851657bc328e6c640fde671b4f7446586ef882c5/R/sesameData_getManifestGRanges.R)
supports HM450 and EPIC hg38 through their address objects. That is a
future independent native-reference comparison, not the actual historical
file census. Package licence does not silently relicense separate archives.
The [Bioconductor EPIC B4 hg19
annotation](https://bioconductor.org/packages/release/data/annotation/html/IlluminaHumanMethylationEPICanno.ilm10b4.hg19.html)
is another licensed package route, but is a different build/manifest;
do not substitute hg19/B4 or EPICv2 for pinned hg38/B5.

## Execution candidate

[Dedicated reference-only
workflow](../../.github/workflows/historical-platform-reference.yml)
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

## 5 December — actual first free-hosted reference census

[Run
47468162200](https://github.com/edithatogo/rare-venomics/actions/runs/47468162200)
passed on PR candidate `b3b29623f7cb3ff0be48f634531e2262af175ba9`,
tree `0d95f63b3ad9df4a2e370d9ff98d7af413212ad7`, base
`05d0c58c8ebabe56051e5ede3cef690876df7d02`.
Independently downloaded artifact 15910890129, 1023 bytes,
SHA-256 `5ca9a13e3b915cece614201666e3ad17ff9efc590e18d30c36d89310935b20a3`;
one receipt.json member, ZIP CRC passed. Source contract SHA-256
`3d1ae6d93e089afa8aebb336c9d59c1349df08352547980e752620b381731277`.
All four actual input sizes and SHA-256 values equal the existing pinned
contract (20,909,345 total compressed bytes). No input bytes uploaded.

| Canonical CpG identifier inventory | Count |
| --- | ---: |
| HM450 | 482421 |
| EPIC v1 | 862927 |
| Shared | 449521 |
| HM450 only | 32900 |
| EPIC only | 413406 |

| Shared-probe disposition | Count |
| --- | ---: |
| Same unique historical autosomal coordinate and strand | 438061 |
| Coordinate conflict | 742 |
| Strand conflict | 0 (absent from nonzero receipt counts) |
| Duplicate anchor | 56 |
| Coordinate unavailable or outside selected autosomal universe | 10662 |

All denominators conserve; 438061/449521 (97.45%) share a unique
historical anchor. This is not proof of identical measurement
properties, mask eligibility, biological comparability, clinical QC,
or an admitted common feature family. Preserve all dispositions.
Compare with the independently accepted 408966-coordinate native
HM450 denominator and qualify EPIC's native reference/masks next;
do not replace the smaller native denominator with these historical
counts.

The actual reference command (including source transfer and parsing)
took 7.179 s, four CPU affinities, peak process RSS 567898112 bytes,
MemAvailable 14980308 KiB, available temporary disk 94121189376 bytes.
This is workload-specific technical execution on the standard free
Ubuntu runner. The observed free disk (~94.1 GB) is much higher than
the published generic 14 GB SSD specification previously used for
planning; do not treat this one observation as a guaranteed capacity
or proof of full-size model/runtime fit. Memory and disk must be
measured at execution. No weights, no human data, no paid runner.

The successor reconciles #96's accepted policy on main and responds
to independent review. Keep qualify_limma.py in the path filter:
qualify_preprocessing.py imports its digest, require and other
helpers directly; changing these can alter validation in the
reference job. Missing MemAvailable is now reported as null, not
zero and not a reason to fail an otherwise valid reference census.
The actual original run had a valid measurement. Local YAML and
inline Python compilation plus eight synthetic orchestration
scenarios (including unavailable memory telemetry, one ordinary
success and six rejection cases) passed using mocked network and
comparator, exact successor workflow Git blob
`e11240bf933ac3041c377298bc7b9bfd2ba87a0a`.
Actual refreshed reference/strict/native-hook/provider/review and
receiving-main acceptance remain pending. Original technical result
retained; no scientific status or N1 change.

## 5 December — exact-tree receipt and bounded stopping decision

\#98 merged into main `0e68d158af1f8fc424fb774d7990ac2cbbdedeea`, exact tree
`e917c676ad76563e9c460c9417f9e39efe994e1a` after actual native-hook
artifact 15910851354 (SHA-256
`2c6e4d70285fc438c16601e2793fe4288b971147bd07d23aad79c3b450c5a755`, 52 unique
CRC-valid entries, 34/34 strict checks), reference artifact 15910407624 (SHA-256
`68f41bb141c31e2c2f890453d4287dd48cb2d4a56615461d53160c1112b799ff`), all
required statuses and exact-head review. Independently downloaded receiving-main
[reference run
47470359473](https://github.com/edithatogo/rare-venomics/actions/runs/47470359473),
artifact 15911641564, 1022 bytes, SHA-256
`8f4c5f11870ed91ed9b4086a1cd18cf132620748e89458e4b28e021e1b2c3d36`, one
CRC-valid JSON receipt. The source revision, reference revision, contract hash,
four input byte lengths/hashes and every aggregate count match the intended
receiving evidence (source revision is the actual receiving-main commit rather
than PR merge candidate). 6.349 s, peak RSS 564572160 bytes, four CPUs,
available memory 14912328 KiB and free temporary disk 94121308160 bytes. Main
full strict run
[47470359494](https://github.com/edithatogo/rare-venomics/actions/runs/47470359494)
was still in progress at the initial receipt inspection; the completed result is
recorded below. See the [selected-consumer
decision](t02-replication-route-2026-12-05.md) for the B2/B5 discrepancy
arithmetic and the owner's direction to stop further generic harmonisation
development. No probe equivalence, masks, cohort admission or model/clinical
execution.

## 5 December — completed receiving-main strict qualification of #98

[Strict CI
47470359494](https://github.com/edithatogo/rare-venomics/actions/runs/47470359494)
completed successfully on receiving-main
`0e68d158af1f8fc424fb774d7990ac2cbbdedeea`. GitHub Actions confirms successful
strict-verification and privacy-and-secrets jobs; the PR-only dependency-review
job was skipped on this push. The [strict
artifact](https://github.com/edithatogo/rare-venomics/actions/runs/47470359494/artifacts/15911951536)
is 258160 bytes with provider SHA-256
`d999addaf0f090c1e04836595fa69511427fa28dbf489c0673fa505ed6dea7be`, bound to
that exact main commit. The [prior independent artifact review recorded on
PR #99](https://github.com/edithatogo/rare-venomics/pull/99#issuecomment-7430739147)
reports 50 unique CRC-valid entries, 34/34 strict checks and 175 harness tests
passing, no dirty paths, exact tested PR source-content SHA-256 reproduced and
elapsed 202.398 s. The run conclusion, job outcomes, artifact identity, size and
digest were rechecked against GitHub Actions metadata; the archive contents and
timing are attributed to that earlier review, not a new download or replay.

Together with receiving-main reference run 47470359473 above (all four hashes
and all aggregate counts reproduced), the bounded historical reference census
under #98 has completed receiving qualification. This is not scientific probe
equivalence, native EPIC mask or transcript qualification, cohort/sample
admission, clinical QC, an N1 freeze, or human-data inference. Preserve the
original pending and failed candidate observations as historical evidence;
PR #99
itself still requires fresh exact-tree strict/native-hook and applicable
receiving checks.
