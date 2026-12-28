# Public retrieval comparison, 28 December 2026

Keep lexical retrieval as the control. On 26 answerable questions, BGE-small
with lexical fusion placed the correct source first 22 times, compared with
21 for lexical alone. The prespecified change in mean nDCG@10 was +0.0169
with a grouped 95% interval from −0.0096 to +0.0515. This is below the
+0.05 target, and the interval includes both zero and the target. The lower
endpoint is above the −0.02 margin in this sample. The sample is too small
and too closely curated to select a model or validate abstention.

All seven rankings found every answerable source within five positions.
All seven offered candidates for **all four absent targets** and returned a
nominated wrong alternative in the top ten for each. Both primary methods
put a nominated wrong alternative first in three of those four cases.
Review the cited work or concept itself before using any suggestion.

## What was measured

The [questions and candidate cards](panel.json) use public facts and
original wording. The [source map](sources.json) supplies the exact source
revision, file hashes, zero-based record locations, field names, persistent
identifiers and links. All 18 PMID records were checked against PubMed.
Six more works were checked against Crossref by DOI. The HPO entries give
half-open byte ranges in the exact release recorded in the
[ontology receipt](../ontology-source-receipt.json). This project uses the
Human Phenotype Ontology, release 2026-09-01, provided by the Human
Phenotype Ontology Consortium. See [HPO terms][hpo] and the
[rights record](../../dataset-rights.md). No article passages, private
narratives, participant values, original assay files or ontology export
are included.

Each of three streams contributes eight work descriptions, four search
questions, two short-citation lookups and one absent case. The concept set
adds 12 descriptions and nine questions, including one absent case. A
citation match identifies a work. It makes no claim about shared people,
specimens or events. Concept retrieval uses the query and document roles
of the locked models. Symmetric similarity and clinical interpretation
remain untested.

The author selected and paraphrased the questions and cards together.
Two agents working in separate contexts read only those cards, queries
and [review rules](review-rules.txt) during the first pass. They share a
model family. The [judgments](judgments.json) preserve their independent
answers and one difference in foil selection. Both agents confirmed the
pre-scoring correction from a comparison to coverage of two stages. All
1,080 pairs have judgments. Of the 30 questions, 26 each have one
distinct source and four have none. The 31 query–foil pairs count at
most once per question per metric. This fixed test is separate from
training, tuning and development fixtures. It has no human reference,
random sampling or guarantee against model pretraining overlap.

[Selection and freeze](freeze.json) retain the N0 and N1 searches and
the five frozen input hashes. The original reviewer instructions retain
their exact bytes in a plain-text transcript. Their pre-scoring name in
the freeze is `review-rules.md`.
[Protocol](protocol.json) defines the
estimand and reference comparison. The [review](review.json) records N2,
dissent and source checks. [Observed results](observed.json) retain the
per-question top ten, receipt identities, resources, all 15 slices per
method and 4,096 paired group resamples per interval. The 16 answerable
groups keep related topics together. They cannot establish biological
independence. Interpret all secondary comparisons descriptively.

## Results by stream

Values below are binary nDCG@10. RD is rare disease, V01 covers human
event publications, V02 covers comparative animal publications and HP
covers concept lookup. The last column counts answerable questions with a
nominated foil before the answer in the first ten.

| Ranking | All 26 | RD 6 | V01 6 | V02 6 | HP 8 | Foil ahead |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lexical | 0.9213 | 1.0000 | 0.9385 | 1.0000 | 0.7904 | 5 |
| BGE + lexical | 0.9382 | 1.0000 | 1.0000 | 1.0000 | 0.7991 | 3 |
| BGE | 0.9524 | 1.0000 | 1.0000 | 1.0000 | 0.8452 | 3 |
| MiniLM | 0.9163 | 0.9385 | 0.9051 | 1.0000 | 0.8452 | 5 |
| MiniLM + lexical | 0.9098 | 0.9385 | 0.9385 | 1.0000 | 0.7991 | 5 |
| MedEmbed INT8 | 0.9524 | 1.0000 | 1.0000 | 1.0000 | 0.8452 | 3 |
| MedEmbed INT8 + lexical | 0.9524 | 1.0000 | 1.0000 | 1.0000 | 0.8452 | 3 |

Primary MRR@10 rose from 0.8942 to 0.9167. Two target ranks improved
and one declined. MiniLM alone reduced mean rank quality in RD and V01.
MedEmbed INT8 matched BGE on these aggregate relevance scores, despite
different complete orders. Neither Google challenger qualified for this
run. The [gated model](../biomed-embeddings-2026-12-18/README.md) still
requires access, byte verification, reference vectors and separate tests
of its own dimensionalities.

## Execution costs

One cold download and one offline process per model on Linux x86-64,
Python 3.12.16. Seconds include process startup. RSS is the process high
water mark in bytes. These are local observations.

| Encoder | Asset bytes | Cold s | Offline s | Cold RSS | Offline RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniLM | 90,871,461 | 73.284 | 1.222 | 224,415,744 | 218,648,576 |
| BGE-small | 133,804,886 | 118.548 | 1.569 | 310,390,784 | 303,595,520 |
| MedEmbed INT8 | 34,787,755 | 34.401 | 1.324 | 161,763,328 | 155,676,672 |

All runs produced 66 unit vectors of width 384 with zero observed replay
difference. No input exceeded 37 tokens. A 36-row float32 document matrix
would occupy 55,296 bytes before IDs or index overhead. The report
separately measures serialized vector storage. Self-consistency cannot
validate a publisher reference or justify a scientific use.

## Reproduce

Run at the source version of this package. The measurement command uses
the [shared locked encoder](../../../scripts/dense_encoder.py) in two
fresh processes. Use a new temporary folder. Download only the three
entries in the [model lock](../../../tools/dense-retrieval/model-lock.json).
Keep caches and vector files outside the repository.

```sh
set -eu
umask 077
tmp=$(mktemp -d)
python3.12 -m venv "$tmp/venv"
py="$tmp/venv/bin/python"
"$py" -m pip install --only-binary=:all: --require-hashes \
  -r tools/triage-reranker/requirements-linux-x64-py312.lock
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1
for model in minilm bge-small medembed-small-int8
do
  "$py" -B -W error scripts/biomed_relevance.py measure \
    --folder "$tmp/measure" --model "$model"
done
"$py" -B -W error scripts/biomed_relevance.py report \
  --folder "$tmp/measure" --output "$tmp/observed.json"
python -B -W error -m unittest scripts/tests/test_biomed_relevance.py \
  scripts/tests/test_dense_retrieval.py scripts/tests/test_dense_encoder.py
```

The offline tests verify the retained report and recompute every metric
from its candidate IDs. Reconstructing complete orders requires the
vector receipts or fresh measurement. Compare candidate IDs and metrics
separately from machine-dependent timing, resource and receipt digests.
The recorded SHA-256s identify content. They cannot authenticate an
untrusted source or confer release authority.

## Package size and replay

Two readers rejected records above 128 KiB. The T09 record approached that
limit before the next evidence handoff. Both readers now accept individual
package records up to the pinned Conductor limit of 1 MiB. The advisory
reader keeps its 4 MiB total. Dense retrieval enforces a 16 MiB total for
the split registry. Each reader checks the running total before decoding
the next record. The existing field and text limits still apply. Source
digests cover the complete file, including bytes outside the text view.

The reader change affected the ranking module digest. The first offline
replay detected that difference in two tests. Rebuilding the report from
all six saved encoder receipts changed only the source and report digests.
All 210 query rankings and 105 metric summaries matched. The original
resource measurements and judgments remain fixed. All twelve development
comparisons against the earlier implementation also matched. The second
development run skipped the separate held-out panel.

## Separate repository comparison

The [historical comparison](repository.json) records the existing A07
[protected run][a07] on four held-out snapshots from four families.
It uses the [A07 protocol](../advisory-public-2026-12-27/README.md)
and keeps unresolved judgments separate. The lexical package shortlist
recalled 0.8333 of positives on average and the BGE hybrid shortlist
recalled 1.0000. Mean package recall at five was 0.5000 for lexical,
0.8333 for MiniLM reranking, and 0.8333 in both hybrid arms. Each arm
retained at least 12 false package suggestions across three evaluable
cases. The lexical baseline is counted once. This retrospective check
cannot establish prospective routing precision. It provides no evaluation
of a biomedical model on repository tasks. No labels, issue actions,
milestone changes or repository automation follow.

[a07]: https://github.com/edithatogo/rare-venomics/actions/runs/52075612067
[hpo]: https://human-phenotype-ontology.github.io/license.html
