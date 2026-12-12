# Bounded engineering receiving — 7 December 2026

This archive reconciles completed engineering deliveries and their observed
receiving records. It closes only the declared bounded implementation
increments qualified by the linked evidence. Scientific parent
tracks and all 54 milestone identifiers, statuses and dependency edges
remain unchanged. Preserve the original failed and superseded attempts;
an eventual passing successor does not change their outcomes.

## Actual integrated identities and receiving outcomes

1. Delivery: #112, missing-only comparator

   Main commit: `7138047db7ed86bd41392f351a44ae3ba8a7c2c4`

   Main tree: `862ee5d37925b4247faa00c92e5a33b35ef1c1d9`

   Receiving Strict CI:
   [47595119157](https://github.com/edithatogo/rare-venomics/actions/runs/47595119157),
   success

2. Delivery: #113, including superseded #114

   Main commit: `de4ba1d1b104d223f503ebe4d650d081e81f4cf1`

   Main tree: `b49765e80b956948e92fed68387521bdee5bc0cc`

   Receiving Strict CI:
   [47813513728](https://github.com/edithatogo/rare-venomics/actions/runs/47813513728),
   success; review chronology below

3. Delivery: #135, clinical fact router

   Main commit: `71ee525615de188c35537dcce20ab2b177b61356`

   Main tree: `1ba2c891ed5c6f6dc3f1becf08b017e8023bf650`

   Receiving Strict CI:
   [47793251817](https://github.com/edithatogo/rare-venomics/actions/runs/47793251817),
   failed; verified security-repair successor below

4. Delivery: #136, synthetic named-artifact verifier

   Main commit: `c86ddda6755d2441bd7bfe986a4b912f88e352b8`

   Main tree: `765b7f277138eec93eb6ed29605e4cb40937c0a5`

   Receiving Strict CI:
   [47800698893](https://github.com/edithatogo/rare-venomics/actions/runs/47800698893),
   success

5. Delivery: #140, including superseded #141

   Main commit: `ef7cdc910fbfe036f530a835087ce80d183ae00c`

   Main tree: `c9fd02c15b77c590c79914b40501b512ecf4c14e`

   Receiving Strict CI:
   [47807563918](https://github.com/edithatogo/rare-venomics/actions/runs/47807563918),
   success

6. Delivery: #137, vocabulary/measurement

   Main commit: `a5c9426b3f347f12f4e146195fe3eb4e8c48c869`

   Main tree: `2a8f8c165a4ce07ffe16bcf7279eb09986f5ee0e`

   Receiving Strict CI:
   [47809738270](https://github.com/edithatogo/rare-venomics/actions/runs/47809738270),
   attempt 2 success

7. Delivery: #143, coordinated security/toolchain repair

   Main commit: `3e3d37ef7c7ba8347c86306da9dff06d97730472`

   Main tree: `16ca526e7f88d6becfcaf7f9341b260fee65e784`

   Receiving Strict CI:
   [47820334000](https://github.com/edithatogo/rare-venomics/actions/runs/47820334000),
   success

8. Delivery: #142, including superseded #139

   Main commit: `a24c289837b39161c51b374815dfafc862a9f4f7`

   Main tree: `7d98d42fd6d27ca6ea4fd6f3fab7ae3f4f3e7927`

   Receiving Strict CI:
   [47821371310](https://github.com/edithatogo/rare-venomics/actions/runs/47821371310),
   success

\#135's original receiving failure is retained. The
[#138 security repair](https://github.com/edithatogo/rare-venomics/pull/138)
records the two serde_json 1.0.154 advisories, the original artifact and the
minimal 1.0.157 correction. Its actual main
`ae906efdab6718a1bfd4ae3a604c9ae76266d2da` passed
[47797316048](https://github.com/edithatogo/rare-venomics/actions/runs/47797316048).
The router and its test below were independently fetched at that successor
and match #135 byte-for-byte. This is successor reception, not a green
original #135 run.

The separate
[#144 maintenance
receipt](../../../research/qualification/merged-branch-maintenance-2026-11-24.md#7-december--observed-homepage-and-branch-cleanup-completion)
records actual homepage receiving and guarded branch deletion; the T00 plan
owns that completed maintenance increment. #143's
[actual qualification
receipt](../../../research/ci-plan.md#7-december--actual-coordinated-repair-integration)
retains the exact artifact, native-hook tree and specialised checks.
No renewed deletion, history rewrite, publication or new workflow is
authorised by this archive.

## Final Silver qualification evidence

The refreshed #142 head `be99a8f5983cc33bc9879dcf3fce3a55997568eb`
passed current-base independent review without findings, all four required
checks and Codecov patch 100%. Downloaded [PR run
47820489625](https://github.com/edithatogo/rare-venomics/actions/runs/47820489625)
artifact 16059577984: 267340 bytes, SHA-256
`7f4a8118bef0bd01eaf1bb418514204da25eae4ab39c7766cb6e0f1e17071075`,
52 unique CRC-valid members. The actual installed-hook replay records base
`3e3d37ef7c7ba8347c86306da9dff06d97730472`, candidate
`53a0cd55d12cd4c21567b37129d28128368e7612`, the receiving tree above,
and `hook_passed: true`. Full strict scope passed 34 checks, 278 harness
tests and 96/96 changed executable lines; strict command 206.272 s.

The separately downloaded receiving-main artifact 16061055525 has
265516 bytes, SHA-256
`43eb561178fdd83f813f200debc698724fa40fcb4de44f6e35e9c2383a7ea497`,
50 unique CRC-valid members. Clean exact receiving main passed the same
34 checks, 278 harness tests and 96/96 changed lines; strict command
261.410 s. No failed or omitted checks. Its source-content digest
`2f759d1bbb7173f60aafd3eb8b4212d072e6b2b8a84b92c72e29bc91b95d1e37`
matches the qualified hook candidate. These timings are observed receipts,
not a controlled performance comparison. The required Codecov check
completed at 22:33:46 Brisbane; the observed merge was 22:33:49.

## Exact code and test identities

For #112–#140, the code/test objects below were compared with main
`5a10b8b3df8ab0d41df51f0fb2beea47e5033008`. #136's original receiver
is explicitly distinguished from its #140 extension. The #142 identities
were also confirmed against final receiving main
`a24c289837b39161c51b374815dfafc862a9f4f7`; all six changed source, test
and plan objects match the qualified candidate. The eighteen current
code/test rows below match that final receiving tree; the nineteenth row
explicitly preserves #136's superseded original receiver.

1. Delivery: #112

   Path: `scripts/clinical_extraction_baselines.py`

   Git blob: `f08c5f8aee9332ac389ae4e8f63a4e70e8a9c38d`

2. Delivery: #112

   Path: `scripts/tests/test_clinical_extraction_incremental.py`

   Git blob: `e6f8bcd2d30a167be3ad1f91dbd4c4c63295c391`

3. Delivery: #113

   Path: `scripts/clinical_extraction_eval.py`

   Git blob: `792310ada38f039abe10dfcca004b770b17aa12c`

4. Delivery: #113

   Path: `scripts/tests/test_clinical_extraction_paired.py`

   Git blob: `4f9aad184046660b102696d71212a6f291e61d7a`

5. Delivery: #114 via #113

   Path: `research/qualification/v01-annotation-reference-sources-2026-12-06.md`

   Git blob: `c05f73523c1fbd82d3704916309526ce208affd7`

6. Delivery: #135

   Path: `scripts/clinical_cdm_route.py`

   Git blob: `c6e9dde9ab0448b05690e6165a25ceaf2afaeb91`

7. Delivery: #135

   Path: `scripts/tests/test_clinical_cdm_route.py`

   Git blob: `a0a3e132e633bc4954ff7f93174900c04e036f7d`

8. Delivery: #137

   Path: `scripts/omop_vocabulary.py`

   Git blob: `4799b9427c6817652d8252c03025ba1aa7d3712b`

9. Delivery: #137

   Path: `scripts/tests/test_omop_vocabulary.py`

   Git blob: `8eb2c4521c87df50c6a2adb5aa3d65f091797c14`

10. Delivery: #137

    Path: `scripts/omop_measurement.py`

    Git blob: `58f588c4d566b967011cc770cde7f69d80632d5a`

11. Delivery: #137

    Path: `scripts/tests/test_omop_measurement.py`

    Git blob: `48130813f9d5934fce0e4159b7e230e48dbfbe01`

12. Delivery: #136 original

    Path: `scripts/named_artifact_receiving.py`

    Git blob: `35759f9ce1689b3826dc598a60efa9dfc163f85a`

13. Delivery: #136

    Path: `scripts/tests/test_named_artifact_receiving.py`

    Git blob: `a2c510e0645076cecc4eb78f082921b86b1ea7ce`

14. Delivery: #140 extension

    Path: `scripts/named_artifact_receiving.py`

    Git blob: `d2da5cb326e74c8be29f1c04889f938589dde982`

15. Delivery: #140

    Path: `scripts/tests/test_common_region_gold.py`

    Git blob: `fb17b2652478ae0b8919dade51d77f0436988f02`

16. Delivery: #142

    Path: `scripts/molecular_silver.py`

    Git blob: `b05eaa0ce75f95155deb8032fd41733e0611b3f6`

17. Delivery: #142

    Path: `scripts/tests/test_molecular_silver.py`

    Git blob: `aee5c95aba425febcec31fbba09aafba63236673`

18. Delivery: #139 via #142

    Path: `scripts/venomics_dwc_context.py`

    Git blob: `318771f8e408afc7ca7686c5c64896f1493e4010`

19. Delivery: #139 via #142

    Path: `scripts/tests/test_venomics_dwc_context.py`

    Git blob: `d2ae01eb7f8a0d9d94bf96afd733d3b9ce2b73df`

## #113 review chronology and independent postmerge check

The retained [#113
review](https://github.com/edithatogo/rare-venomics/pull/113#issuecomment-7449510257)
names `5cd4fec73f08bd89fb8dc1efdcc396720faf87ea`; the retained
[#114
review](https://github.com/edithatogo/rare-venomics/pull/114#issuecomment-7449639606)
names `0900aedbd363d3d9b67e18fcbb6d54da02f58da2`.
Their respective evaluator/test and annotation-document blobs were fetched
at those exact reviewed revisions and match the delivered objects above.
The [supersession
record](https://github.com/edithatogo/rare-venomics/pull/114#issuecomment-7480914660)
preserves #114's delivery through #113. An independent premerge review
receipt explicitly naming final consolidated head
`b3e6f0d7970f5d46f37f378ad3e9485ddf1f72a1` was not verified in those
discussions. The exact combined-head review timing remains a historical
evidence gap.

The [retrospective independent
review](https://github.com/edithatogo/rare-venomics/pull/113#issuecomment-7481985936)
was performed on 7 December after integration. It reviewed the complete
four-file final patch, confirmed the main tree and unchanged payloads,
and found no blocking correctness or safety findings. Actual focused
execution used the exact fetched evaluator and both evaluator test modules
in memory on Python 3.12.16: six tests passed. A separately computed
direct whole-group deletion oracle passed 12288 cases covering
missing/null/correct/wrong predictions and shared, distinct and single
group assignments; it checked agreement deltas, group-deletion ranges
and paired-count conservation. Existing evaluator-test blob:
`233a558cf13e6c2086a1e8430d4f80c3df8f34df`.

This focused replay is not the pinned full strict qualification. It does
not retrospectively establish premerge review. Source feasibility and
published aggregate/reference checks are distinct from admitting an
external clinical benchmark; no corpus records or audio were acquired by
that independent review.

## Bounded outputs and remaining limits

- **V01 clinical receiving:** missing-only supplementation, paired exact
  agreement and descriptive group-deletion sensitivity use invented
  examples. PriMock57/ACI-BENCH remain source candidates, with repeated
  encounter/reviewer dependence and independent annotation requirements.
  The OMOP receiver is synthetic routing, vocabulary preflight and the
  explicitly selected numeric measurement boundary; no real Athena
  completeness, production CDM load/DQD or clinical ETL is accepted.
- **T02/T03/T07 artifact receiving:** the
  [#136 actual-format
  receipt](https://github.com/edithatogo/rare-venomics/pull/136#issuecomment-7478516474)
  verified all 26 payloads using the external summary digest and only the
  allowlisted synthetic native export. The
  [#140
  closure](https://github.com/edithatogo/rare-venomics/pull/140#issuecomment-7480398309)
  records exact-tree qualification and receiving success. Its Gold view
  retains all five frozen regions: two tested, two insufficient-common
  and one coordinate-conflict, with held effects null. This performs no
  scientific refit, direct joint contrast or equivalence decision.
- **Research evidence:** the existing
  [retrospective
  bundle](../../../research/qualification/t07-synthetic-native-receiving-2026-12-07/README.md)
  retains the observed input/parameter/environment/result identities and
  the pinned central verifier/renderer's BPMN/Mermaid/lineage sources.
  Its JSON and diagram objects are unchanged. The original native
  artifact remains ephemeral; a durable source mirror is not established.
- **T01 molecular / V02 context:** the former projects declared synthetic
  individual observations and explicitly linked specimens against a
  hash-bound fixture HPO subset; real reference and official production
  schema qualification remain separate. The latter preserves eight
  public source metadata records and two source taxon identifiers,
  independent-animal count null and scientific admission false.
  It does not infer physical specimens, organisms, events or human
  exposure linkage. Final integration acceptance is limited to the
  observed receiving records above.

These scopes do not complete T00, T01/T07 method and admission, T02/T03
results, V01/V02 science or conditional T05/T06. Preserve the existing
source/use and institutional decisions, biological/event independence,
scientific QC and post-QC design, actual selected-workload qualification,
independent annotation, N0/N1 before analysis, and N2/N3 at their stated
stages. No cohort admission, clinical performance, disease effect, N1
freeze, new data release or publication is claimed. The next work remains
with those existing owners and justified consumers; this archive creates
no new engine, dependency, workflow or scientific gate.
