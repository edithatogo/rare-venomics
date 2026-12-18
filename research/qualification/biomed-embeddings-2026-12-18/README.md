# EmbeddingGemma for Biomedicine: qualification protocol

## Source and current status

The publisher released this model in December 2026. The
[candidate record](candidate.json) captures observed public documentation
and explicit unknowns. The publisher reports a modular text/vision
encoder and a 768-dimensional space, with trained 512- and
256-dimensional truncations. Its model card reports comparative
biomedical results; those are not Rare Venomics validation.

The [Hugging Face card][hf] requires acceptance of access conditions.
The [publisher card][card] identifies HAI-DEF terms and a smaller
text-only LiteRT-LM candidate. Both immutable revisions and listed
asset sizes were observed through the authenticated Hub connector.
The canonical configuration read was denied for the connected token.
No model bytes or verified SHA-256 were obtained; the Hub Git object
IDs are not SHA-256 hashes. No model execution or inference is claimed.
See [access and smoke evidence](access-smoke-receipt.json).

[hf]: https://huggingface.co/google/embeddinggemma-biomed
[card]: https://developers.google.com/health-ai-developer-foundations/embeddinggemma-biomed/model-card
[terms]: https://developers.google.com/health-ai-developer-foundations/terms

## Runtime and integrity

Review [HAI-DEF terms][terms] and the exact artifact's access and
redistribution conditions first. Do not accept terms or disclose account
details on behalf of the owner. Prefer free standard hosted CPU for
eligible public inputs only when model access is compatible with its
credential-free policy. Otherwise use an explicitly approved isolated
offline environment; keep this route held if unavailable. No access
bypass, third-party inference API, additional billing, weights in source
control, or credentials in public pull request workflows.

Compare the publisher text-only LiteRT-LM bundle and the canonical
Sentence Transformers implementation. Do not assume the existing
ONNX encoder can load Gemma 2, and do not export or redistribute
converted weights without rights. Pin exact runtime, revision, input,
asset sizes and SHA-256 hashes. Disallow unreviewed remote code.
Use the existing retrieval contract and retain immutable receipts.

Use the model card's asymmetric retrieval prompts (SearchQuery for
queries and title/text for indexed documents), not one universal
prefix. Compare symmetric phenotype similarity separately. Bind
prompt, tokenization, chunking and pooling to the model and index.
Use matching index/query dimensions and re-normalize truncated
vectors in float32; never mix embeddings across revisions or backends.

Before observing evaluation outcomes, freeze numerical tolerances
for each precision/backend, including finite unit-vector checks,
cosine agreement and top-k tie behavior against the publisher
reference. Test empty, long, duplicated, contradictory and malformed
inputs; explicit source identifiers retain deterministic priority.
No model output may become an identity or permission assertion.

## Text retrieval experiment

Use public, rights-cleared source metadata and appropriately licensed
abstracts or passages; preserve DOI/PMID, original source locations,
source hashes, permission and text boundaries. No patient records,
unapproved clinical narratives or hidden identifiers enter public CI.
Start with public phenotype concepts and literature descriptions.

Define three separate research tasks before the holdout is opened:

1. Literature retrieval: rare disease, clinical toxinology and
   comparative venomics references, including paraphrases and synonyms.
2. Phenotype semantic similarity: HPO-linked synthetic or public
   descriptions, including negation, age and onset contrasts.
3. Evidence deduplication: source-linked near duplicates versus
   overlapping but independent studies or differently reported events.

For development only, use synthetic non-patient examples. Examples
include a rare-disease concept described using a synonym versus a
nearby but different HPO concept; a negated versus affirmed feature;
and two publication descriptions from different study lineages.
Do not treat these examples as independently judged holdout data.

Freeze corpus, query IDs, eligibility, grouping, original-source
references, relevance judgments, tie rules, and test split before
choosing thresholds. Use study/family/lineage grouped holdouts where
applicable and preserve temporal separation for historical PRs.
Have independent domain reviewers judge the held-out relevance;
retain disagreements, adjudication and unjudged cases. Keep
development queries and judgments separate from the holdout.

Compare lexical retrieval and reciprocal rank fusion with MiniLM,
BGE-small, EmbeddingGemma 2 when qualified, and biomedical
EmbeddingGemma at 768, 512 and 256 dimensions. Report missing
comparators as unavailable. Use matched corpora, query sets,
eligibility, and ranking rules; report any model-specific effective
context limits, retrieval prompts and preprocessing.

Primary proposed metric: nDCG@10 on independently judged queries.
Secondary: Recall@5/10, MRR@10, false matches on hard negatives,
unjudged coverage, and source attribution accuracy. Freeze the
primary contrast, minimum worthwhile gain, non-inferiority margin,
sample size and paired group-bootstrap uncertainty protocol before
testing. Report stream-specific estimates and negative transfer,
not just pooled means. Treat false assertions as review failures;
use original-source review and abstain when evidence is unresolved.

Record cold/warm wall time, throughput, peak RSS, weight/cache bytes,
truncation and index footprint. Prefer the smallest representation
meeting the frozen performance margin and measured resource budget.
No success claim follows solely from a lower-dimensional model card.

## Repository operations comparison

The existing dense retrieval pilot owns public package/issue/PR/CI
candidate ranking and the advisory reranker. Evaluate it separately
using historical grouped temporal holdouts. Compare biomedical versus
generic models and the existing lexical baseline. Do not assume
clinical-domain gains transfer to issue triage. The observer and
dependency graph remain authoritative; no automatic label, agent
dispatch, closure, approval or readiness follows.

## Scientific modality gates

Use the existing N0/N1 protocol, source permissions and independent
scientific admission for each subsequent modality. Single-cell
RNA-seq requires the exact publisher gene vocabulary and expression
serialization, donor/study-grouped evaluation, suitable specialist
baselines and independent replication. Medical image experiments
require a rights-cleared actual consumer, patient/study-grouped
splits and modality-specific benchmarks.

Bulk methylation, bulk RNA-seq, venom proteomics and arbitrary assay
vectors are outside initial validation. Similarity cannot establish
participant/specimen linkage, causal effect, diagnostic validity
or therapeutic action. V01 owns human events; V02 owns animal
identity/assay evidence; T06 owns host-response evidence. No new
perturbation or toxin optimization is part of this protocol.

## Review and receiving evidence

The intake is planning-only and non-executable. PR 371 must be
received before changing its model lock or adapter. Qualify actual
runtime execution, numerical reference agreement, retrieval quality,
scientific admission and any actual-device claims independently.
Recheck exact source, runtime and input hashes on material changes.
No execution, independent review or receiving-main check is claimed
by this document. Retain actual outcomes and missing evidence in
the work package; do not edit generated milestones or archive the
unqualified parent.

## Fixed-synthetic smoke harness

The disjoint smoke harness is `scripts/biomed_litert_smoke.py`.
It performs no downloads or network calls, verifies size and a reviewed
SHA-256 before loading the optional CPU runtime, and tests the three
trained dimensions using fixed synthetic text. It reports only norms,
dimensions, timing and provenance, not text or vectors.

Run the offline helper controls using the repository test convention:

```sh
python -m unittest scripts/tests/test_biomed_litert_smoke.py -v
```

After access, artifact and runtime qualification, invoke the smoke test
in an approved isolated environment with the reviewed local model and
its independently obtained SHA-256:

```sh
python scripts/biomed_litert_smoke.py \
  --model /path/to/approved/model.litertlm \
  --sha256 REVIEWED_MODEL_SHA256
```

LiteRT-LM 0.21.0 is the proposed publisher-documented runtime; it is
not yet dependency-hash-locked or executed. A smoke success would not
qualify numerical reference equivalence or scientific retrieval.
