# PR 217 — independent exact receiving acceptance

**Decision: accepted for the exact source/consumer candidate.** Receiving-main execution, biological results and publication remain separate.

| Identity | Verified value |
| --- | --- |
| PR head | `5484fd48ece979bf425decff130896b88ad618ca` |
| Current base | `9a2fdc8c91ea3e9e141748a4011129e5a47a37ea` |
| GitHub synthetic merge | `08d898a10b3f70cc7fde13ec888cf983acc41a46` |
| Candidate/merge tree | `4af76b13a34fdd7ee2156f5b3e9eee28f01a5826` |
| Changed blobs | 121, independently matched to remote Git, merge tree, shared objects and the separate staged-guard snapshot |
| PR 188 ownership | All seven paths unchanged or still absent |

The complete source fingerprint was independently recomputed from all 1413 committed file blobs: `bc23fcce89f294e709d2bc5b74c5c6ed60074be3f7412a68c890ea9d564fb6ee`. It matches the actual hosted verification receipt.

## Actual installed native hook and required checks

I independently downloaded GitHub artifact **16520100517** from Strict run **48778786085**, verified its **312,979 bytes**, SHA-256 `7a7f8768773f3e7005123bde6640e5d838181332aaaecbf4792bb40ded0fd6db`, and every ZIP CRC. Its actual native-hook receipt records base `9a2fdc8c91ea3e9e141748a4011129e5a47a37ea`, synthetic candidate `08d898a10b3f70cc7fde13ec888cf983acc41a46`, tree `4af76b13a34fdd7ee2156f5b3e9eee28f01a5826`, replay commit `bb04089ae240a891e5befbe8331eb3e7233af06a`, and `hook_passed: true`. The actual hook-success log is present.

The associated Strict receipt passes **44 of 44 checks**, with full scope, no failed checks and no not-applicable checks. Its source revision is correctly the base: the real hook runs before committing with all **121** candidate changes staged. Its complete source fingerprint and exact dirty-path inventory bind the candidate; this is not a clean-main receipt.

Active ruleset **28329335** requires four exact App-bound checks. All succeed on the exact PR head:

- `strict-verification`, `privacy-and-secrets`, and `dependency-review`: GitHub Actions App **15368**.
- `codecov/patch`: Codecov App **254**.

The ruleset enforces the current base and has no bypass actors. The actual native privacy report has zero blocking findings and no reviewed dispositions. Its binary-PDF and original-CP1252 coverage gaps remain explicit.

## Source, protocol and ownership preservation

Manifest `14b337ebf4e2e3c37154d72543a2135805eccc051a8efe6c0d5c662e7d52fbb9` selects **164 objects / 411,489,657 bytes**. All received metadata blobs match their selected size/hash identities; the 91 static originals remain the previously independently verified bytes. Required eAtlas metadata, acknowledgement and source conditions remain intact.

Freeze `24b6b45d3a0c50900d7d7f538e2466d37ce5129664a3458d262bdedf61f4c016` and N1 anchor `de6fec78eaeb24da8d2e4dc916df235b82d74ff3` are unchanged. The protocol, numerical input manifest, immutable Hub revision and all **30** bound code/evidence files match exactly. No biological effects were run by this reviewer.

## Separate assurance failures remain recorded

The automated OpenGrep qualification failed on stale exact-source/finding metadata. I ran the actual SHA-256-pinned **OpenGrep 1.33.1** on both the baseline and current source. The baseline exactly reproduces the old disposition, and the current scan finds the same two format-required Git SHA1 calls with zero analysis errors. Complete finding records differ only in locations; the publisher AST differs only in its reviewed URL tuple. Independent full-payload SHA256/size checks remain. The existing nonissue rationale is supported at current bytes; a narrowly bound metadata refresh is still required for that automated check. Root has assigned it to the ensuing substantive N2/results increment.

The job labelled Release inventory/Grype failed before Grype ran. At the exact failed-job Hub revision, its historical assurance root-card payload and guarded preimage differ from the later **12,878-byte** first-results card; the other three release metadata files match exactly. The workflow, plan, pipeline, manifest and source files are unchanged from base. This preserves a correctly refused obsolete notice preimage; it is not a Grype vulnerability result or a regression in the URL-only publisher change.

Repository-health retains **157 formatting findings across 16 paths**. Frozen review bytes, independent historical receipts, the root-card preimage and mandatory source acknowledgement must remain intact. Mutable authored prose can be repaired with appropriate manifest/hash reconciliation. No scanner rule or threshold was weakened.

## Next boundary

Root may merge this **unchanged** candidate through the normal protected route. If head or base changes, rebind the receipt. Actual receiving-main Strict must pass before the fixed trusted-main VIT consumer or publication; complete-family results/N2 and immutable remote readback follow afterward.

The initial privacy failure, native staged preflight and separate assurance classification remain preserved. This reviewer made no shared-file edits, public comments, merges, publications or real biological-effect runs.
