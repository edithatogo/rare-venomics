# Independent publisher-extension review

**Decision: accepted before execution for the exact additive publisher extension and active verifier pin repair.** Final release packaging and hosted readback are separate gates.

The publisher changes only its closed literal source list. An independent comparison of the complete Python syntax tree, with that one tuple neutralised, is identical to the base implementation. All 102 previous URLs remain. The 91 additions exactly match the independently verified selection: 31 PRIDE originals, 59 GEO CEL files and one MDPI supplement ZIP, totalling 408,300,158 bytes. There is no downloader, upload, credential, permission, wildcard host or command change.

Every new exact URL validates. All 728 independently constructed neighboring variants are rejected, covering scheme, query, fragment, sibling filename, port, userinfo, host and noncanonical path. The new repository test also covers the 91 additions and two unselected neighboring objects.

## Failure found and repaired

The first full 116-test run recorded four failures and 22 errors because the active metadata verifier still bound the preceding publisher hash. The repaired verifier changes only its operational REVIEWED_PUBLISHER_SHA256 to the reviewed implementation. Its BASELINE_PUBLISHER_SHA256 and the historical first-results freeze are unchanged. A second independent full run passes all 116 tests. Both attempts are recorded; this review does not replace the failed attempt with a success claim.

The historical first-results runner will intentionally reject changed current-main publisher bytes because its original freeze pins the complete module. Its accepted source commit, original freeze and retained outputs remain the exact-source reproduction route. The new VIT freeze must bind the newly reviewed publisher bytes.

## Source completeness and rights

All 31 PRIDE originals were previously verified by full size/SHA256; all 30 search outputs also agree with two source SHA1 representations. All 59 CEL originals match local acquisition size/SHA256, pass full gzip CRC checks, have the expected Calvin magic/version and match the exact original GSM metadata URLs. The MDPI archive matches size/SHA256 and passes ZIP CRC for all five expected supplement members. No new effects were computed.

PRIDE metadata supplies CC0 for its deposited dataset. NCBI molecular-data distribution policy retains submitter rights, so the GEO sources are not relabelled with an accession-specific CC0 licence. The MDPI article/XML explicitly identifies CC BY 4.0 and the associated supplements. Final packaging must retain source-specific notices and attribution, including the separately reviewed eAtlas requirements.

Correct local source identities do not prove a later provider download or Hub publication will succeed. The existing full byte-length/hash checks remain mandatory. Final manifest, integrated current-source CI and actual immutable readback have not been claimed by this review.

## Reviewed identities

| File | SHA256 |
| --- | --- |
| tools/hf-release/publisher.py | `6b5ed58dad428184a4a4867ee23fc93fee8edaabdc5704043c6a308ffd1ccbbe` |
| tools/hf-release/tests/test_publisher.py | `89cfd3db24846f19d59dc8f290f9da45741eb029b08ec4abbe89a3727753755c` |
| research/releases/2026-11-22/hub-staging/verify-metadata.py | `25da48ce058151904ad005b3b54607ac5def0fb67d45588d778eeec78bb7e272` |
