# T07 synthetic native acceptance and retained outputs

This record closes the local replay gap for the existing invented T07 fixture: the selected original inputs and native outputs, the complete Gold projection, the observed execution receipts, and their interpretation are now retained together. The observed bounded byte and projection checks passed. Scientific status remains `not_assessed`; publication remains `not_published`; Hugging Face dataset preservation remains **held**.

The earlier [v1 receiving bundle](../t07-synthetic-native-receiving-2026-12-07/README.md) remains unchanged. That record retained the 241-byte verification result and the temporary source-artifact reference. This successor retains the 28 selected TSVs and the previously only digest-recorded 4,014-byte Gold projection. It is a new observed attempt, not a retrospective claim that these bytes were durably saved during the earlier run.

## Question and observed result

Can the reviewed synthetic subset of the 29 November native export be replayed without the expiring CI archive, while preserving the complete frozen regional denominator and its held values?

Yes, for this bounded engineering case. The primary attempt `local-retained-receiving-20261207-03` began at `2026-12-07T13:27:30.181405+00:00` and completed at `2026-12-07T13:27:30.200414+00:00` using CPython 3.12.16. It verified 26 inventory-listed files from a retained set of 28 original TSVs (30,833 bytes). The additional two files are the outer summary and output inventory. A second fresh attempt produced identical verification and Gold bytes. The output digest matches the earlier observed Gold projection.

| Result | Retained file | Exact SHA-256 |
| --- | --- | --- |
| Byte verification; 241 bytes | [result.json](attempts/local-retained-receiving-20261207-03/result.json) | `f63f531055d45488384fd676691ed7bb660a2c33ec728c109cfff734f42dedc5` |
| Complete regional projection; 4,014 bytes | [gold.json](attempts/local-retained-receiving-20261207-03/gold.json) | `eb05d43f10ad76be387c20b72380ade93c62659d1c01c45537c31a156546192d` |
| Actual timing, source identities and derived counts | [receipt.json](attempts/local-retained-receiving-20261207-03/receipt.json) | `3f62de54c81f7288a763bca05239aab453bd8b0087eed2589433e55db3821add` |

The run identity is `sha256:258c63ac672991cf3074cdc26cedd6e24667ec3c8e52d1620db1094fd84cfc39`. [run.json](run.json) binds the definition, attempt, exact outputs and diagrams. [interpretation.json](interpretation.json) binds each claim to an output role, digest and literal JSON Pointer value; it is itself bound by the run's evidence inventory.

## Meaning of the retained regional output

The complete denominator contains five frozen regions. `tested` means that the existing native fixture emitted and the receiver accepted a regional fit. Effects are the existing case-minus-control values on the `M_log2_ratio` scale. The two synthetic study labels do not establish participant independence or clinical replication.

| Frozen region | Status | Common count | Discovery effect | Replication effect |
| --- | --- | ---: | ---: | ---: |
| chr1:0:1000 | tested | 3 | -0.13547790987992417 | -0.33440865214078586 |
| chr1:1000:2000 | tested | 3 | 0.7185318825702313 | 0.517391782931587 |
| chr1:2000:3000 | insufficient_common | 2 | null | null |
| chr1:3000:4000 | insufficient_common | 2 | null | null |
| chr1:4000:5000 | coordinate_conflict | 2 | null | null |

The Gold file retains all native effect, standard-error, degrees-of-freedom, p-value, BH and confidence-interval fields for the tested regions. For the three held regions it retains the frozen probes and audit counts, with null common membership and null study fits. Those nulls preserve an unaccepted comparison; they do not encode zero effects. The projection computes no new fit or test and makes no equivalence or biological inference. `scientific_admission`, `clinical_inference` and `n1_frozen` remain false, and `independence` remains `not_assessed`.

| Claim | Actual result binding | Interpretation limit |
| --- | --- | --- |
| All native inventory bytes match the pinned summary | `byte_receiving`: `/verified_files`, `/summary_sha256`, `/output_inventory_sha256` | Integrity alone does not authenticate the producer. |
| The original small synthetic payload is retained | `execution_receipt`: `/observations/retained_files`, `/observations/retained_bytes` | This is the selected native-named fixture, not the mixed source archive. |
| All five regions and all three holds remain represented | `execution_receipt`: `/observations/region_dispositions`; `common_region_gold`: `/regions/2` through `/regions/4` | No new scientific acceptance follows from preserving an output. |
| Replays are deterministic and rejected attempts are preserved | `replay_checks`: `/deterministic_outputs`, `/existing_attempt_refusal`, `/source_pin_rejection` | These are engineering replay checks. |

## Retained data, provenance and expiry

[retained-inputs.json](retained-inputs.json) lists every selected member, original ZIP member name, byte count, SHA-256, role and immutable producer-source reference. Its paths are relative to this evidence directory. All 28 TSVs under [native-named](native-named/summary.tsv) were selected from the explicit original receiving allowlist before copying. The ZIP had 88 unique members, passed its CRC check, and matched its 39,441,568-byte length and SHA-256 `393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf`.

The source was [native workflow run 46244370477](https://github.com/edithatogo/rare-venomics/actions/runs/46244370477), artifact `15303996739`, produced at revision `1a91b6568cdc63edfc27141c61b5e72d21571413`. The artifact was created on 29 November 2026 and its observed expiry is **13 December 2026 at 09:08:57 UTC**. That expiry belongs to the source archive; the selected committed fixture has no CI expiry. The complete archive was not copied into this record.

The producer's [qualify_reference.R](https://github.com/edithatogo/rare-venomics/blob/1a91b6568cdc63edfc27141c61b5e72d21571413/scripts/tests/qualify_reference.R) creates the accepted fixture in an explicit local synthetic block using invented probe/sample names, declared design vectors and sine/cosine matrix formulas. The [named native test](https://github.com/edithatogo/rare-venomics/blob/1a91b6568cdc63edfc27141c61b5e72d21571413/scripts/tests/test_native_named_consumer.R) creates discovery/replication by formula and exports only those study bundles and their results into `native-named`. Before retention, all 600 matrix cells, sample/design identities, output memberships and exported source hashes were checked against that producer lineage. No human or unrelated technical-assay payload was selected. The original native summary reports R 4.5.2 and limma 3.66.0; this attempt consumes their retained outputs and does not re-execute R.

The medallion roles here are narrow: original export bytes are retained Bronze evidence; the byte-verification receipt records the bounded Silver receiving checks; `gold.json` is the existing receiver's complete synthetic regional projection with its admission flags still false. These engineering regression fixtures do not complete the central standard's default Hugging Face dataset-preservation route. That route remains held pending the existing source-bound release process. No publication workflow, external write, dataset licence or access decision is created by this record.

## Reproduce without downloading the archive

Use a checkout providing the two exact receiver files at source revision `11ce72351bfba6db344231129c95a7a182cfd4cc`. Their immutable GitHub locators, Git blobs, sizes and SHA-256 values are in [parameters.json](parameters.json). The replay driver verifies those identities before importing the existing functions. It does not replace them with a new receiver implementation.

From that checkout, choose a **new, nonexistent** output directory whose parent exists:

```sh
python research/qualification/t07-synthetic-native-acceptance-2026-12-07/replay.py \
  --source-root . \
  --output /tmp/t07-new-attempt \
  --attempt-id local-retained-receiving-new
```

The driver writes deterministic `result.json` and `gold.json`, plus the actual environment, execution log and timing/source receipt. An existing output directory is refused before writes. A newly created failed attempt retains its environment, error receipt, log and any outputs already produced. A new run ID is required when the source, retained inputs, parameters, pipeline, protocol or environment definition changes; a repeat of an unchanged definition needs a new attempt ID. The helper's output alone does not silently overwrite or extend this archived envelope.

The saved [primary log](attempts/local-retained-receiving-20261207-03/execution.log), [repeat receipt](attempts/local-retained-receiving-20261207-04/receipt.json), and [checks-final.json](checks-final.json) record the two actual successful attempts and unchanged-byte overwrite refusal. The intentional [source-pin rejection receipt](attempts/source-pin-rejection-20261207-02/receipt.json) and [rejection log](attempts/source-pin-rejection-20261207-02/execution.log) preserve a changed scratch-source rejection with no success outputs. This failed negative control remains visible alongside the successful attempts. The first local attempts 01/02 and source-pin rejection 01 are also retained, with their exact [pre-formatting driver](history/replay-before-formatting.py.txt), [checks](history/checks-before-formatting.json) and [history note](history/pre-formatting.json). The final protocol applies the repository UTC alias and formatting policy; fresh attempts 03/04 and rejection 02 bind those final driver bytes. All observed result and Gold bytes remain identical.

## Standard, diagrams and limits

The envelope, schema and diagram renderer are pinned to [repository-standards revision 2806127b19b0f0d50a457586a553cf1b18c72351](https://github.com/edithatogo/repository-standards/tree/2806127b19b0f0d50a457586a553cf1b18c72351). [tooling.json](tooling.json) records the exact central standard/schema/tool blobs and the temporary Python 3.12.16 / fastjsonschema 2.21.2 tool environment. No central schema or renderer is vendored here and no repository dependency was added.

[graph.json](graph.json) is the single diagram source. [pipeline.bpmn](pipeline.bpmn) and [pipeline.mmd](pipeline.mmd) were generated by the exact central renderer; [lineage.mmd](lineage.mmd) is its generic evidence-lineage view. The pipeline shows both retained success and retained rejection. It is a non-executable descriptive graph, without executable gateway semantics or a claim of BPMN XSD/visual certification.

The central verifier checks envelope shape and definition identity; it does not read artifact bytes, authenticate rights or provenance, or establish scientific validity. The current receiver checks, retained manifest, output-bound interpretation and repository evidence-integrity regression supply the local byte/result checks. A full environment lock, owner-device qualification, production-schema certification, actual cohort admission, participant independence, clinical acceptance and N1 freeze remain outside this observed run. Repository review and receiving-main acceptance are separate gates; parent scientific tracks remain open.
