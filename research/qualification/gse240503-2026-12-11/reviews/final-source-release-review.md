# Independent final source-release review

**Decision: accepted for the exact source release**, manifest SHA256 `16646f0ae838308c74d6675135ee8ca2763ded3dc16f88ab2f7ed3311532974a`. This is a source-selection decision. Full native/hosted receiving and actual Hub publication remain separate gates.

## Exact selected package

The release contains **32 declared objects, 46,607,587 bytes**: three source originals totalling 45,672,587 bytes and 29 metadata/qualification objects. Every selected object was independently read in full and matched its declared SHA256 and length. The existing publisher prepared all 32 plus two generated objects locally: **34 payloads, 46,639,026 bytes**. Fetch and upload were disabled; this is not a publication receipt.

| Original source | Bytes | Interpretation |
| --- | ---: | --- |
| GSE240503 processed workbook | 45,365,446 | Early sorted-Th2 RNA-seq expression source; exact exported stage remains unresolved |
| PMC11599746 article XML | 251,976 | Original CC BY 4.0 publication, with attribution and third-party terms intact |
| SysTACT code archive | 55,165 | Static provenance only; original Zenodo CC BY 4.0 and README MIT statements both retained |

## Biological and measurement boundaries

Independent direct parsing reproduced **18,763 features × 187 assays**, including all **3,508,681** finite measurement cells and all sample/series joins. Repeated source labels corroborated by filename donor tokens identify **38 people**: ten healthy controls, 14 venom-allergic participants and 14 pollen-allergic participants. Visit schedules and filename time codes are group-specific. These source-labelled people differ from the nominal enrolled cohort, and 187 assays do not mean 187 independent people.

The archived source code explicitly calls the filename prefix a batch. All 20 code directory families match the GEO prefix families after one literal pilot-study suffix removal. That establishes the authors' convention; it does not recover complete preparation batches or prove batch adjustment. Seven member identities and all 14 line-bound static findings checked against original bytes. No archived R or shell source was executed.

The code's 188-assay/39-person and 18,345-feature stages differ from the deposited 187-assay/38-person/18,763-feature matrix. It describes a voom expression path and passes its expression matrix to the shown correlated-person fit without explicit observation weights. Missing counts, workspaces, demographics and exact workbook export prevent an exact replay claim. The source remains scientifically unadmitted.

## Rights, metadata and Git fidelity

The NOTICE preserves the NCBI molecular-data basis and contributor qualifications; it invents no accession-specific GEO licence. Original article terms remain intact. Both code licence statements are preserved without selecting a replacement or inventing absent licence text. Restricted CyTOF files and the unsuccessful supplementary-file attempts are not presented as acquired sources.

The two GEO scientific projections remove only eight submitter contact headers per record: 1,496 sample lines and eight series lines. All other bytes and line endings are exact. The Zenodo scientific projection preserves exact attribution, source/file/licence fields and the original record hash while omitting unnecessary account IDs, statistics and service metadata. Projections are expressly identified as derived.

The initial staged attempt normalised CRLF. Two exact path-specific `-text` attributes now preserve the reviewed **788,054-byte** and **12,581-byte** projections through Git. Independent staged/worktree and filtered/unfiltered Git hash checks agree. Both remain text diffs; this does not suppress scanning.

## Integration and native-gate limits

The prior 36 input registrations and every analysis stage remain unchanged. Both new entries have empty consumer lists and publication mode. The original curation manifest remains `14b337eb…`; VIT N1 and freeze remain unchanged. All 30 historical bindings still match executed source `768335fe…`. The new publisher is deliberately a different current file and does not silently refresh that freeze.

The actual initial native gate also blocked 20 optional SVG path-coordinate matches. Each context was independently inspected, with no matched numeric values exported. The pinned committed-blob review mechanism cannot waive staged findings. Omitting that optional rendering while retaining its private failure/original evidence and the pre-existing reviewed PNG, aggregate table and plot source is a narrower public selection. It is not a change to scanner recognition, thresholds, privacy pins or numerical results. Final VIT selection is reviewed independently.

A fresh actual native gate and required hosted receiving must still pass. Actual source delivery is established only by a later successful publisher receipt and immutable Hub readback. This final review stays outside the manifest to avoid circular hashing.
