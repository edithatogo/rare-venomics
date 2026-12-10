# T05 — MethylGPT artifact and source readiness

**Bounded increment:**
[PR #61](https://github.com/edithatogo/rare-venomics/pull/61)
accepted. Archive integration is separately qualified. No released factor/weight
file, model runtime or scientific acceptance.

## Accepted evidence

- [Original immutable artifact
  receipt](../../../research/qualification/methylgpt-artifact-readiness-2026-11-29.json):
  upstream release v1.1.2 at 7b137f593caa941ee5b12b803ff98759c1d5c90c. Eight
  asset identities, exact source manifest and reconstructed vocabulary digest.
  All 49,156 ordered probe IDs verified by reconstruction; actual release
  payload retrieval remains held.
- [Six-profile toy PPCA replay and source
  review](https://github.com/edithatogo/rare-venomics/pull/61#issuecomment-7255058930):
  upstream class and independently calculated posterior; 18 coefficients and 48
  reconstructed values, ten focused checks; GSE228820 reference feasibility, no
  verified independence.
- [Full-size synthetic PPCA
  replay](https://github.com/edithatogo/rare-venomics/pull/61#issuecomment-7255149770):
  synthetic 49,156 by 1,536 factors with disjoint support, three profiles, ten
  checks and 152,076 comparisons. Retain the observed numerical errors and
  resource limits in the linked receipt; neither the pretrained parameters nor
  the official device were used.

## Integration receipts

1. Boundary: Base

   Exact evidence: ef195d46c47ad97fb5427a2de44298395028bfdb

2. Boundary: Reviewed head

   Exact evidence: 9dceb6a81f2d874b0b9c635e151d30056907d6e8

3. Boundary: Qualified merge candidate

   Exact evidence: a8e810580f77e5abaf01dca008a0134577d6ec0f

4. Boundary: Qualified and received tree

   Exact evidence: 1b18637bc4cbca94a786f491814d5960fdf0805a

5. Boundary: Actual native hook

   Exact evidence: f980a239a4cd31d8df8c88571f0ce2de74c3c1b4

6. Boundary: Premerge

   Exact evidence:
   [46255406265](https://github.com/edithatogo/rare-venomics/actions/runs/46255406265),
   artifact 15307553518, 257,065 bytes, digest
   0b490e840b761f55d0cf57b2f61dc560e855fd45651d86d614c5e4142cce34e7, 52 valid
   ZIP members, 34/34 checks; privacy/dependency/coverage passed

7. Boundary: Independent review

   Exact evidence: [Completed no
   findings](https://github.com/edithatogo/rare-venomics/pull/61#issuecomment-7254862507)
   on exact head

8. Boundary: Merged revision

   Exact evidence: c6f93c6f296823b5e51c3893726a054371a91049

9. Boundary: Receiving

   Exact evidence:
   [46256883753](https://github.com/edithatogo/rare-venomics/actions/runs/46256883753),
   actual artifact 15308424484, 255,155 bytes, digest
   bb70a191a18a961119cd2af5609aaba913b0eb3eda8431154652013887710684, all 50 ZIP
   CRCs valid, clean exact merge, 34 distinct zero-exit checks, elapsed 186.813
   seconds; privacy, inventory and coverage passed, PR-only dependency step
   skipped

10. Boundary: Source content

    Exact evidence: Candidate and receiving digest
    0dda5e2f8b8d7670a62eb86188c62c11477d69b0d93204f5a8a76896b0d33f49

11. Boundary: Coverage

    Exact evidence: Exact receiving Codecov patch status 60143567116 success

Do not represent the diagnostic numerical tolerances as accepted scientific
tolerances. No branch deletion claimed. Actual pretrained core verification,
full model/API equivalence, runtime security lock, independent-reference
provenance, scientific QC, institution/official device, N1 and parent T05 remain
open. The next optional reconstruction consumer reuses existing T01/T07
boundaries; no mandatory new dependency or T02 delay.
