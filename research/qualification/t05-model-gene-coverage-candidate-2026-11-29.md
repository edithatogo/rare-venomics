# T05 — Native gene mapping coverage candidate

Date: 29 November 2026 (Australia/Brisbane). Public reference metadata only.
Extends the received [HM450 vocabulary
replay](https://github.com/edithatogo/rare-venomics/pull/63)
without a second acquisition workflow, new annotation source or runtime
dependency.
This does not establish pathway eligibility, measured cohort coverage or model
accuracy.

## Implementation and executed tests

The new function in [model_eval.py](../../scripts/model_eval.py) receives exact
hash-pinned vocabulary and T07 native hg19 CpG–Entrez pair bytes. It retains
literal probe identity and distinct gene IDs, rejects
missing/duplicate/malformed
pairs and invalid axes, and reports mapped probes, unique pairs, represented
genes, genes with >=3 mapped probes, and genes retaining all reference pairs.
The three-probe count is descriptive, not a gene/pathway acceptance threshold.
Do not conflate this native hg19 identifier mapping with the separate hg38
regional coordinate coverage or silently merge replicated EPIC IDs.
The existing [bounded
workflow](../../.github/workflows/model-reference-replay.yml)
now reads the one additional already-qualified member and uploads aggregate
counts only. The original region receipt fields remain unchanged. No additional
network input; preserve the existing artifact-expiry limitation.

RED: missing helper caused the focused unittest import to fail.
GREEN: eight focused test methods passed using PYTHONPATH=scripts and
coverage run --branch --source=scripts --omit='*/tests/*' -m unittest discover
-s scripts/tests -v; 147 statements and 82 branches, 100% local coverage.
YAML parsing and compilation of the exact inline Python passed.
No full pinned local toolchain or device pass claimed.

Actual accepted native receiving ZIP artifact 15303996739 (39,441,568 bytes,
digest 393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf,
all CRCs valid) contains the 12,397,886-byte gene pair table with SHA-256
53f7f2715bbb34b6dee461c704b51b6e6654454513d5fe6121c37a7383323ac0.
The earlier seven-ID synthetic vocabulary challenge
(digest 45cd513e71d624f34acf8d61f7def015d2dfab9ba0bb9d9e5a68f2fb3d2f7b32)
was replayed against that full actual mapping. An independent CSV dictionary
reader grouping sets of probes by gene reproduced every count:

| Field | Reference | Synthetic challenge |
| --- | ---: | ---: |
| Mapped probes | 312,815 | 5 |
| Distinct CpG–Entrez pairs | 344,498 | 5 |
| Represented genes | 18,962 | 2 |
| Genes with >=3 mapped probes | 18,060 | 1 |
| Genes retaining all reference pairs | — | 0 |

Measured helper elapsed 1.040 seconds on the disposable local environment.
The exact released vocabulary comparison remains pending the new hosted
replay, independent artifact review, current-base strict verification and
receiving-main checks. #64 has separate writer paths and precedes this merge
if qualified; refresh the current base without discarding other work.
No pretrained model or actual cohort data downloaded. No GO/Reactome coverage
or enrichment inferred from gene counts; only qualify a pathway family using
its own pinned source and actual named consumer. Preserve all T05 tasks,
scientific and device gates.
