# Source delivery independent review — 10 December 2026

**Bounded source and engineering review complete.** No open code finding remains
within the documented invocation-owned serial-cache scope. Final registry
reconciliation, exact-current-base hosted qualification, protected integration,
receiving-main and actual Hub publication remain unaccepted by this review.
Scientific admission, N1 and disease-effect fitting remain separate.

The [machine-readable v2
receipt](source-delivery-independent-review-2026-12-10.json) retains each
finding, actual check, amendment, limitation and exact reviewed file identity.

## Reviewer and candidate

Actual separate agent `/root/final_package_review` independently inspected
implementation and source evidence under R05 (bioinformatics) and R06
(reproducibility/governance). One reviewer covered both roles; this is not two
independent reviewers or a human panel. The exposed model label was ChatGPT,
GPT-6 Astra Pro; no exact deployment version was exposed. R01–R04 scientific
decisions were not applicable to this storage-only increment and are not counted
as passes.

Base: `c61f5d8684912f8171c34d9f56336f117dab5284`, plus the exact uncommitted
working-file hashes below. No raw clinical/event data were inspected, no new
source download or remote mutation occurred, and only this receipt pair was
written by this reviewer. At review time the three source candidates were not
registered; PR194 owned the shared graph/ledger until receiving.

## Findings

### FP01

**Role / severity / status:** R05 / observation / resolved

The only cleanup call follows return from commit_verified_payloads, whose
successful return follows verification of all release payloads at the returned
immutable commit. Failed commit/read-back tests retain the source. Successful
commit creation alone cannot activate cleanup. Preserve this ordering; require
actual hosted receiving separately.

### FP02

**Role / severity / status:** R05 / observation / resolved

The downloader returns true only after exclusive final hard-link creation;
pre-existing verified files return false. Identity checks include device, inode,
size, mtime and ctime. All five changed-path fixtures and deduplication passed.
The observed implementation supports bounded invocation ownership and no
recursive removal. Retain pre-existing, changed, nonregular, failed and dry-run
files.

### FP03

**Role / severity / status:** R05/R06 / observation / resolved

The stat/identity check followed by unlink is not an atomic compare-and-delete
operation against arbitrary concurrent filesystem writers. The reviewed contract
uses an invocation-owned serial cache. No claim of safety under hostile
concurrent mutation is made. Keep that scope; do not broaden concurrency
guarantees without a separate design and qualification.

### FP04

**Role / severity / status:** R05/R06 / observation / resolved

Cleanup errors remain distinct from verified remote success. The next registered
release still runs the measured free-space check. Logical removed byte counts
are separate from measured free space. Passing synthetic serial-budget tests
demonstrates behavior, not a throughput or physical disk-reclamation benchmark.
Record actual runtime measurements before claiming performance benefit.

### FP05

**Role / severity / status:** R05 / blocking / resolved

The first inspection found the superseded
e86483eaf14ee7de5c409236d82f9cbdd46830490a5ae7bea3278842f4a4805b operational
pin. Root repaired it. A fresh independent read confirms the exact current
1d93d8a647e15114994d63d8b5224ee43072bdac368eee85f448973a99dff0e1 publisher pin.
The intermediate mismatch is resolved by actual repair and re-verification;
historical baseline
1641709238710f6496b3fed1d8983aa9fa3f867cc50cd68753df69a85a447aea remains
unchanged. No further pin change unless the publisher changes.

### FP06

**Role / severity / status:** R06 / observation / resolved

All seven retained originals were independently rehashed and their lengths
matched. Six complete gzip CRC checks and all ten XLSX ZIP member CRCs passed.
Exact URLs matched the retained official SOFT metadata. This supports identity
and bounded format-integrity claims for 19,494,824 source bytes, not assay QC or
complete PII clearance. Preserve the original labels/bytes and stated scientific
limits.

### FP07

**Role / severity / status:** R06 / observation / resolved

All four selected rows match exact URLs, HTTP 200 with unchanged resolved URLs,
expected/received lengths and full SHA-256. Their sum is 1,871,191,717 bytes.
The failed first ChIP stream is retained in the receipt and excluded from this
manifest. This independent comparison is not a second large download. Complete
stream qualification does not establish a locally retained original or immutable
Hub publication. Require the ordinary publisher to fetch and match the full pins
before any publication claim.

### FP08

**Role / severity / status:** R06 / minor / resolved

The original four-source receipt says remaining source padding. The helper
received and hashed remaining/trailing source bytes, but did not verify that
they were zero padding. In this current review, remaining source padding means
remaining/trailing bytes received and hashed; zero padding was not verified.
This explicit clarification resolves the claim while preserving the original
receipt unchanged. Read the retained receipt together with this amendment. Do
not assert verified zero padding.

### FP09

**Role / severity / status:** R06 / observation / resolved

The H1 receipt has zero gzip members and a vacuous all_nested_gzip_crc_passed
true. Its limits correctly state CRC not applicable. The notice describes bigWig
magic identification. Magic-byte recognition is not full binary decoder
validation, and absence of notice-token matches is not exhaustive rights or PII
assessment. Retain those explicit limits; do not count a zero-member CRC
observation as a positive gzip qualification.

### FP10

**Role / severity / status:** R06 / observation / resolved

Both source URLs, lengths and SHA-256 values exactly match the prior qualified
receipt. Both metadata-object pins also match current retained bytes. Source
byte total is 5,812,694,831. This review compared prior qualified evidence; it
did not redownload the two matrices or claim fresh source hashes. Receive actual
publication/read-back through the existing pipeline.

### FP11

**Role / severity / status:** R05/R06 / observation / resolved

All three manifests passed the actual validator. All eleven selected
external-source URLs were exact allowlist literals. Qualification records
declare empty scientific consumers and false scientific admission, N1 and
effect-fitting flags. The three candidates cover thirteen original source
objects and 7,703,381,372 bytes; selection alone is not completed transfer or
scientific use. Review eventual pipeline registrations for the same
empty-consumer scope and unchanged scientific definitions.

### FP12

**Role / severity / status:** R06 / observation / held

At review time the three candidates were not registered. PR194 owned the shared
graph/ledger paths until receiving; no changes to them were made by this
reviewer. No current candidate hosted hook replay, full current-base checks,
receiving-main identity or actual publication was established here. This is a
bounded source/code review, not final integration or scientific acceptance.
Conduct additive final registry review after the receiving base settles, then
observe exact-candidate hosted and protected receiving outcomes.

## FP08 — explicit amendment to the retained source receipt

The original [four-source
qualification](array-chromatin-source-qualification-2026-12-10.json), SHA-256
`1d9ae05a46bf1f8cb139454a258cf64cfcf049e7b5a477914db60ec019ec7271`, remains
byte-for-byte unchanged. It says “full remaining source padding.” This current
review clarifies that phrase: **remaining/trailing source bytes were received
and included in the complete source hash; zero padding was not verified.** No
assertion is made about the semantic contents of bytes after the standard TAR
end. The original observation is retained and its overbroad interpretation is
resolved by this additive clarification.

The H1 receipt correctly states that CRC is not applicable to its zero gzip
members. Its `all_nested_gzip_crc_passed: true` field is vacuous and is not a
positive gzip qualification. BigWig magic recognition is not full
header/index/data decoding. Notice-token absence is not an exhaustive notice or
PII assessment.

## Actual verification

The independent reviewer ran these focused commands using pinned Python 3.15.2:

```text
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python -m unittest discover -s tools/hf-release/tests \
  -p test_pipeline.py -k cleanup -v
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python -m unittest discover -s tools/hf-release/tests \
  -p test_publisher.py -k exact_reviewed -v
```

- **8 cleanup regression methods passed in 0.070 seconds**, including the real
  bounded downloader, pre-existing/deduplicated caches, dry-run and failed
  commit/read-back, five changed-path cases, CLI scope, cleanup errors and
  serial release disk budgets.
- **3 exact-URL regression methods passed in 0.002 seconds**, covering exact
  selected URL families and rejection of altered/query/fragment/neighboring
  alternatives.
- **3 manifests passed the actual publisher validator.** All 11 selected
  external-source URLs were exact allowlist literals.
- **7 retained originals were rehashed**; their lengths and SHA-256 values
  matched. All 6 gzip streams passed complete decompression/CRC; all 10 XLSX ZIP
  members passed CRC.
- **4 larger originals** matched complete stream-receipt URLs, HTTP 200
  outcomes, expected/received lengths, hashes and official SOFT references. No
  second large download was performed.
- **2 Wave7 originals** exactly matched the prior qualified pins; no fresh
  matrix download/hash is claimed. All 4 candidate metadata-object pins matched
  retained bytes.
- Root separately reported **114 publisher tests passing in 4.411 seconds after
  the operational pin repair**. That report is labeled as root-reported, not
  another full-suite run by this reviewer.

| Candidate source release | Originals | Original bytes |
| --- | ---: | ---: |
| Seven processed originals | 7 | 19,494,824 |
| Four array/chromatin originals | 4 | 1,871,191,717 |
| Wave7 matrices | 2 | 5,812,694,831 |
| **Total** | **13** | **7,703,381,372** |

The original failed first ChIP stream remains in the four-source qualification
and is excluded from that manifest. The live retry and any resulting candidate
are outside this completed review. All reviewed source scopes keep scientific
consumers empty and scientific admission, N1 and effect fitting false.

## Adversarial review and attempted falsification

**Premature deletion challenge.** A remote commit could succeed while read-back
fails. The complete code path and actual dry-run/conflict/corrupt-read-back
regressions retained sources in those failure states; cleanup ran only after
complete immutable verification returned.

**Ownership challenge.** A cache path could be pre-existing, reused or replaced.
Actual ownership/deduplication and changed-file/symlink/directory/missing-path
fixtures retained ineligible paths. The stat-then-unlink sequence is not an
atomic operation against arbitrary concurrent writers; only the documented
invocation-owned serial cache is accepted.

**Source drift and overclaim challenge.** Exact source/allowlist comparisons and
rehashes passed. Static claim review identified the trailing-byte terminology,
now explicitly clarified in FP08. Binary format decoding, complete rights/PII
assessment and scientific validity were not inferred from format recognition or
intact bytes.

**Strongest alternative explanation.** Cleanup may offer little or no throughput
benefit where runners already have ample disk capacity. Preserved files may
remain unusable for a named biological analysis. These checks establish bounded
behavior and source identity, not performance, donor independence, cohort
suitability, complete disclosure qualification or admission. No benchmark or
hostile-concurrent-writer experiment was executed or claimed.

## Decision and receiving scope

Proceed to additive final registration and shared-ledger review after the
receiving base settles. Preserve the FP08 amendment and serial-cache boundary.
Require actual current-base installed-hook replay, full hosted/provider checks,
protected integration, receiving-main blob verification and immutable
selected-object publication/read-back. Changes to these reviewed files, the
source selections or the receiving base require affected re-verification. No
final integration, publication, numerical contract or scientific acceptance is
recorded here.

## Exact reviewed files

- Path: `tools/hf-release/pipeline.py`; bytes: 40206; SHA-256:
  `b85a8060b42aeb068891863915a07490490d187a87b5af3349830177ccecbd57`

- Path: `tools/hf-release/publisher.py`; bytes: 34831; SHA-256:
  `1d93d8a647e15114994d63d8b5224ee43072bdac368eee85f448973a99dff0e1`

- Path: `tools/hf-release/tests/test_pipeline.py`; bytes: 67461; SHA-256:
  `da1aaafcaf0fc193c42403ca3d37b48d5c920618bb790ad10c73000a4fd12181`

- Path: `tools/hf-release/tests/test_publisher.py`; bytes: 39631; SHA-256:
  `ba0180072a05843ff4c876a0ad734ff8092311a0fe7831c06d0c99f70eb26893`

- Path: `.github/workflows/publish-hf.yml`; bytes: 33113; SHA-256:
  `eda0882435d8127aadbece0bee1c2510ae42d0c5eec4b687530fc6560eee385e`

- Path: `tools/hf-release/README.md`; bytes: 13843; SHA-256:
  `78e9af74bb38d6fa4585b84693c7c9b4da45a4a4ee811c38830e435a04363bee`

- Path: `research/experiments/source-delivery.md`; bytes: 7002; SHA-256:
  `455406728be75dec32e7b610c7d9a87844e353f8e6d420109103ff730f1da961`

- Path: `research/releases/2026-11-22/hub-staging/verify-metadata.py`; bytes:
  12085; SHA-256:
  `02748674d2e79532d747994138593952aca2524b883c3ea6e5fcb36fa90c89c4`

- Path:
  `research/releases/2026-12-10-rare-disease-processed-originals/manifest.json`;
  bytes: 6096; SHA-256:
  `0a92a5e9d80c9d27350a9ccd58758d411d919311e3acb32db3e45584943f1819`

- Path:
  `research/releases/2026-12-10-rare-disease-processed-originals/NOTICE.md`;
  bytes: 3517; SHA-256:
  `14a7b89c50b2c7a2217fb89bf951d39691d78f22d4650d2d922083f6af8dea25`

- Path: `research/qualification/processed-source-qualification-2026-12-10.json`;
  bytes: 35783; SHA-256:
  `e73c8276d51dd65ad5cc31dd1e8665b230a4768d53c6edcdec053a604f534060`

- Path: `research/releases/2026-12-10-methylation-matrices-wave7/manifest.json`;
  bytes: 2474; SHA-256:
  `835e64048be49efdfc369611a64c1895d8b4cd38f7a2bddbac9e619bafb78aa4`

- Path: `research/releases/2026-12-10-methylation-matrices-wave7/NOTICE.md`;
  bytes: 2465; SHA-256:
  `b44fe95a92a9cdfb863c75a30c75a2f6bb7a9940a405e3e5dc4019895c662c3e`

- Path:
  `research/releases/2026-12-10-rare-disease-array-chromatin-originals/manifest.json`;
  bytes: 3770; SHA-256:
  `a22d6a65c9ebc4ea4f9267a39c1778e5b1196970998fc7751f7bee04037ef674`

- Path:
  `research/releases/2026-12-10-rare-disease-array-chromatin-originals/NOTICE.md`;
  bytes: 3742; SHA-256:
  `6e7b3cecdb9180f0e1f3674026cabc1567c226bffdb0f3191c1670a259c7f1d8`

- Path:
  `research/qualification/array-chromatin-source-qualification-2026-12-10.json`;
  bytes: 8440; SHA-256:
  `1d9ae05a46bf1f8cb139454a258cf64cfcf049e7b5a477914db60ec019ec7271`

- Path: `research/qualification/bronze-large-originals-review-2026-12-10.json`;
  bytes: 13742; SHA-256:
  `1c95ba86ea4e2cf8627cd7a19f34b3dd875b1e71f6cb2c02c461593d3b0c70c4`

The operational publisher pin matches the modified publisher. The historical
baseline publisher pin remains
`1641709238710f6496b3fed1d8983aa9fa3f867cc50cd68753df69a85a447aea`. The initial
stale operational pin and its actual repair remain recorded as FP05.
