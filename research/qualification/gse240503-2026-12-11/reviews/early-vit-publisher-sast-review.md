# Independent review: early VIT source list and exact SAST disposition

**Decision: accepted before hosted execution** for publisher SHA256 `9a45820730808641b0a87438cbd2f86436253e2f3a8c378b0dddcf87ca8ea413`, its one-value active operational pin and exact regression changes.

The publisher adds exactly three reviewed URLs: the GSE240503 processed workbook, the PMC11599746 original article XML and the SysTACT Zenodo code archive. All previous URLs remain, including the original PRIDE endpoints. The entire publisher AST is otherwise unchanged. All 24 independently challenged URL variants failed. The existing provider-MD5 requirement is enforced for the new Zenodo object, alongside SHA256 and byte length.

The current complete suite passed **123 tests**. Historical baseline pins and the executed VIT freeze remain unchanged; this does not make that historical freeze valid for a different current publisher.

The actual pinned OpenGrep scan found the same two Git-object SHA1 calls, no pipeline finding and no analysis errors. It exited 1, as expected before an exact reviewed disposition. Every finding field except its source location matches the previous actual scan. The rationale remains valid: Git object identity uses SHA1 with `usedforsecurity=False`, while complete SHA256/size and immutable remote readback remain enforced.

| Current exact finding | Location |
| --- | --- |
| `acfb054a27bd381f35b25d64a66ed9a6334a198fc1d04f96073314c9c560a208` | Publisher line 515 |
| `8df5a345d97c90b770cd88a306261a2ed12583912e472450ab1e5818affae619` | Publisher lines 601–603 |

Only these exact source/finding identities may be refreshed. The scan rule, thresholds and future-drift checks remain intact.

Source checks also confirmed the archive provider checksum/58 ZIP members, both original code licence statements, and exact scientific metadata projections. The article's CC BY 4.0 and third-party exceptions remain intact. No new GEO-specific Creative Commons licence is asserted; no downloaded R or shell source was run.

Final source-manifest acceptance, actual native receiving and authenticated hosted publication remain separate. The two earlier publication failures are retained and their underlying network cause is still unknown.
