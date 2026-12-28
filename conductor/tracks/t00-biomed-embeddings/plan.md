# Biomedical embedding qualification

## Integration boundary

[WP-BIOMED-EMBEDDINGS-01](../../work-packages/WP-BIOMED-EMBEDDINGS-01.json)
registers the biomedical model as a priority challenger, not an enabled
encoder. Its gated access, optional runtime and scientific qualification
form a distinct receiving boundary. The shared
[PR 371](https://github.com/edithatogo/rare-venomics/pull/371)
pilot was received at `d1bf48ac3deb6ae087a94af6d2be2cc2d6b25ef7`.
The [runtime check](../../../research/qualification/biomed-runtime-2026-12-27/README.md)
records the receiving evidence, a later independent replay of the small
encoders and a separate text-only runtime preflight. Keep the shared
model lock and encoder unchanged until access and reference gates pass.

The [candidate record][candidate] is non-executable intake metadata.
The [qualification protocol][protocol] specifies the evidence gates.
Read the [effective policy](../../policy/current.md) and
[capability crosswalk](../../capability-crosswalk.md) before implementation.
The dependency graph remains the sole mutable readiness authority.

[candidate]: ../../../research/qualification/biomed-embeddings-2026-12-18/candidate.json
[protocol]: ../../../research/qualification/biomed-embeddings-2026-12-18/README.md

## Phase 1: access and model intake

- [x] Register the publisher model, license, official documentation,
  reported modality/size limits and initial runtime choices.
- [ ] Confirm the access agreement and permitted execution, storage and
  publication conditions for the precise full or text-only artifact.
- [x] Observe both immutable Hub revisions and listed asset sizes.
- [ ] Verify the model-byte SHA-256, tokenizer/config access and
  hash-locked runtime. The Hub Git object IDs are not byte digests.
- [x] Receive the shared dense retrieval pilot on main and confirm its
  actual small-encoder execution and development-only boundaries.
- [x] Match the two public listings and verify the isolated, hash-locked
  Python runtime locally without weights. Require separate hosted
  preflight evidence and preserve the model access hold.

## Phase 2: optional CPU execution

- [x] Add a separate fixed-synthetic offline smoke harness and unit tests.
  The shared encoder remains unmodified; the actual LiteRT-LM model run
  is held until access and the independently reviewed digest are available.
  See the qualification protocol and access receipt.

- [ ] Qualify the smallest appropriate text-only runtime, with the
  publisher implementation as numerical reference. Reuse the existing
  optional lock where technically suitable; otherwise justify isolation.
- [ ] Measure cold and offline-warm CPU time, peak resident memory,
  download size, effective token truncation and vector index size.
- [ ] Verify task prompts, finite unit vectors and matched 768/512/256
  dimension indexes; normalize truncated vectors in float32.
- [x] Record execution, numerical equivalence and independent quality
  separately. The public runtime preflight ran locally. All three
  biomedical model dispositions remain unverified and held.

## Phase 3: independent retrieval evaluation

- [x] Freeze and independently judge a public metadata panel with
  study, source and phenotype groups. The [dated panel][panel] has
  36 candidates, 30 questions and two agent reviews per pair.
- [x] Compare lexical, MiniLM, BGE-small, MedEmbed INT8 and their
  lexical combinations on the same inputs. Verify cold and offline
  orders separately from model-reference qualification.
- [ ] Compare generic EmbeddingGemma 2 when qualified and the biomedical
  challenger on identical eligible inputs. Preserve this first comparison.
  Require fresh external judgments before a confirmatory decision.
- [x] Report per-stream performance, hard alternatives, no-match returns
  and paired uncertainty. Keep the [repository results][historical]
  separate from public biomedical reference and concept retrieval.
- [x] Retain source identifiers and evidence locations for each card.
  The rankings nominate candidates only. The original work or ontology
  entry still requires review before use.

The prespecified BGE and lexical comparison improved nDCG@10 by 0.0169,
below the 0.05 target. Its interval includes zero. Every method offered
candidates on all four absent targets. Keep the lexical control and
withhold automated decisions, scientific use and model selection.
No biomedical model comparison on repository tasks is claimed.

[panel]: ../../../research/qualification/biomed-relevance-2026-12-28/README.md
[historical]: ../../../research/qualification/biomed-relevance-2026-12-28/repository.json

## Phase 4: conditional research consumers

- [ ] Qualify literature, phenotype and evidence deduplication first.
  T01/rare disease, V01 human events and V02 animal evidence preserve
  separate source and identity ownership.
- [ ] Evaluate rights-cleared single-cell RNA-seq only under the
  publisher serialization contract and separately frozen scientific plan.
- [ ] Consider medical imaging only for an actual eligible research
  consumer with independent modality-specific validation.
- [x] Hold bulk RNA-seq, methylation, venom proteomics and other assay
  representations until a separate method and scientific protocol
  establishes suitability. Do not infer cross-assay equivalence.

## Receiving and promotion

Use the existing native-hook and required hosted gates; read back the
changed blobs on receiving main. This initial intake can be reviewed
independently of the gated runtime. The parent work package stays active
until its evidence boundaries are satisfied. Do not promote scientific
milestones, clinical inference, automatic labels, dispatch or issue
closure on the basis of similarity or a model-card benchmark.
