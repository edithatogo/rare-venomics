# What the public advisory comparison supports

**Keep the deterministic and lexical route as the default.** Retain the
read-only MiniLM and hybrid comparisons for evaluation. No method left the
list empty in any of the nine judgments with no relevant item. Every method
put a relevant label first on the same ten positive label judgments. This
panel gives no reason to add another model, fit a threshold or enable writes.

## Observations

[Main run 52075612067][run] compared the four methods at
`d1a2567c76c75ee3967d7cb779664d8c2cc59668`. The [receiving record][data]
binds the public artifact, 24-file inventory check, four panel members and
bootstrap. The existing verifier reproduced all three comparisons offline.
A separate count from each saved ranking checked the metrics by split and
kind, the paired changes and the same baseline in each comparison.

The [protocol][plan] covers 13 cases in ten families. Each case contributes
one package, label and precedent judgment. Of these 39 judgments, 24 had at
least one relevant item, nine had none and six remain unresolved. All four
methods returned every requested ranking. The table counts each resolved
judgment once per method. It does not treat the judgments as independent
observations.

| Method | Hit at 1 | Hit at 5 | False suggestions / listed | Better / worse / same |
| --- | ---: | ---: | ---: | ---: |
| Lexical | 16/24 | 18/24 | 137/162 | 0 / 0 / 33 |
| MiniLM on lexical | 18/24 | 20/24 | 135/162 | 3 / 2 / 28 |
| Hybrid in lexical order | 16/24 | 19/24 | 139/165 | 2 / 0 / 31 |
| MiniLM on hybrid | 18/24 | 20/24 | 138/165 | 4 / 2 / 27 |

A hit means at least one relevant item appears within the cutoff. The false
count includes each item outside the agreed relevant set in the first five
suggestions on resolved judgments. These are rankings, with no labels applied.
Paired changes compare reciprocal rank for positive judgments and an empty
list for explicit negatives against the lexical baseline.

| Package retrieval on 11 positives | Shortlist recall | Recall at 5 | Mean reciprocal rank |
| --- | ---: | ---: | ---: |
| Lexical | 0.591 | 0.500 | 0.509 |
| MiniLM on lexical | 0.591 | 0.591 | 0.568 |
| Hybrid in lexical order | 0.682 | 0.591 | 0.528 |
| MiniLM on hybrid | 0.682 | 0.545 | 0.581 |

The hybrid shortlist recovered more relevant packages on average. Reranking
that shortlist lost some relevant packages from the first five. On the four
retrospective held-out cases, both MiniLM routes put a relevant item first
on all eight positive judgments. The lexical baseline did so on five. One
held-out judgment had no relevant item, and three were unresolved. The small
split, later inventory and common model family of the two reviewers limit the
conclusion. This exercise does not establish future accuracy.

## CPU observations and decision limits

All three model calls ran offline with cached assets. The BGE encoder took
25.89 seconds for 315 document and 43 query chunks. One chunk was truncated.
MiniLM took 22.71 seconds on the lexical shortlist and 22.91 seconds on the
hybrid shortlist. Its 512-token limit truncated 213 of 302 and 219 of 312
pairs respectively. Process high-water marks were 591,147,008, 654,888,960
and 676,593,664 bytes in that order. The calls share a process. These
measurements cannot isolate incremental memory or predict service latency.

The system took no action by design. No maintainer correction rate was
observed. Keep independently judged new examples, per-label calibration,
maintainer feedback and writer approval as separate requirements. Preserve
the six unresolved judgments and the original frozen files.

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/52075612067
[data]: receiving.json
[plan]: protocol.json
