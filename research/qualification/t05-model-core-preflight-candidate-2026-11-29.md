# T05 — Factor-core structural receipt candidate

Date: 29 November 2026 (Australia/Brisbane). Bounded preflight for an optional
human methylation reconstruction consumer. **Not actual released core,
orthogonality, model-runtime, owner-device or scientific acceptance.**

## Source contract

The [pinned release
exporter](https://github.com/albert-ying/MethylGPT/blob/7b137f593caa941ee5b12b803ff98759c1d5c90c/methylgpt/export_release_ensemble_2026-10-04.py)
writes `core.npz` using `np.savez(mu=core.mu.numpy(), V=core.V.numpy(),
lam=core.lam.numpy(), sigma2=np.float64(core.sigma2))`. The
[pinned model
class](https://github.com/albert-ying/MethylGPT/blob/7b137f593caa941ee5b12b803ff98759c1d5c90c/methylgpt/package/src/methylgpt/model.py)
constructs float32 parameters and contiguous V. The public API constructor uses
the stored sigma2; do not substitute the trace-based loader.

| Member | Expected shape | Source-derived type |
| --- | --- | --- |
| mu.npy | 49,156 | little-endian float32 |
| V.npy | 49,156 by 1,536 | little-endian float32 |
| lam.npy | 1,536 | little-endian float32 |
| sigma2.npy | scalar | little-endian float64 |

The exact source pin is in the [immutable release
receipt](methylgpt-artifact-readiness-2026-11-29.json).
The supported header/layout is deliberately narrow: uncompressed NPY v1.0,
C-order, four exact member names, no encryption, verified immutable private
staging file. A layout change is a hold, not automatic compatibility. The
[inspector](../../scripts/model_core_preflight.py) reuses the existing
hash/size verifier, does not extract arbitrary paths or execute/deserialise
objects, bounds the header and streams at most one MiB of numeric payload at a
time. It rejects wrong shape/type/length, invalid beta means, nonfinite
loadings and nonpositive/nonfinite variances. Passing establishes only this
structural/domain boundary. Do not load concurrently modified files.

## Actual local synthetic tests

RED: the focused unittest initially failed on the missing module.
GREEN: all five test methods passed, including wrong hashes and length,
missing/duplicate/extra or compressed members, corrupt CRC, malformed NPY
headers, wrong dtype/shape/order and invalid numerical values. Local coverage
56 statements, one missed, 26 branches, one partial, 98%; the unexercised
short-payload branch remains explicit. Hosted strict checks and independent
review are separately required. No full pinned local verification claimed.

An independent NumPy 2.3.5 `np.savez` fixture with full dimensions, mu=0.5,
V=0, lam=1 and sigma2=0.08 produced exactly 302,218,214 bytes (same size as
the published artifact, **different digest**). Actual synthetic digest:
`c0aa1f8741010578623be6e76a5274f148c6d5af149a0139dc180841a141f27f`.
All 49,156 means, 75,503,616 loadings, 1,536 variances and one noise variance
were inspected. Actual scan wall time 5.523308136 seconds, process peak RSS
112,400 KiB including imports and fixture preparation. Synthetic file deleted
after test. NumPy was used only to construct the disposable fixture, not as
a repository dependency. Zero V is deliberately not orthonormal: no inference
or loading equivalence is claimed.

Next, retrieve the actual pinned core on the approved device and apply this
preflight, then independently qualify orthogonality, actual model arithmetic,
runtime and resource constraints. Keep clinical cohort and N1 holds.
