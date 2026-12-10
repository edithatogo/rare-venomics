# Observed Hub rate limit and bounded read optimization — 9 December 2026

Catalogue publication completed and was independently read back at
515fb18b81f2c73783d6bf4f90108a20c00d1ba5, run 48082280892, artifact 16177966896
SHA256 67269eca1dd8a4203aa33f8b382eec06126f7c6a062208f7f82a6ca9a086086f. A
subsequent [receiving
replay](https://github.com/edithatogo/rare-venomics/actions/runs/48084317670)
failed after all 18 input releases were verified. Actual receipt ZIP
16178176657, 19,348 B, SHA256
f0cc04b9f1eab3e9ff66a74fd240677696e0b40fa74d27488fc6ef4223c08e1f, 3 unique
CRC-valid members: inventory HfHubHTTPError; catalogue re-verification
explicitly HTTP 429. This proves a rate limit occurred, not that every prior
HTTP error was a 429 or that an earlier durable publication failed.

Ponytail: remove duplicate requests instead of increasing retry frequency,
adding a cache service or changing credentials. Reuse the same immutable
RepoFile metadata when reading a bounded record, check path and size and actual
Git blob or LFS SHA-256; retain actual downloaded bytes and hash checks. Reuse
exact per-output inventory metadata during semantic read-back and batch ordinary
existing input object verification; preserve separate bounded replacement
preimage handling, immutable revisions, complete inventories and semantic
validation. No write retry, new dependency, relaxed checksum or scientific gate.
An isolated local red/green reproduction with actual installed RepoFile and a
synthetic transport double failed on old two metadata calls versus required one,
then both count and corrupt-byte checks passed with new implementation. This is
not a full repository or pinned-client test. New actual repo regression covers
same metadata reuse and corrupt regular and LFS bytes; require full
strict/current-base hook, review and receiving publication. No claim of live
rate-limit resolution yet.

## Prepared diagnostic completion (not yet accepted)

The first candidate Strict run 48085582181 failed at actual installed-hook
verification, 32/34 checks: Ruff formatting of pipeline.py and test_pipeline.py,
and Pyright unknown default dictionary type in the ordinary existing-object
predicate. Original artifact 16179067389 SHA256
a506a8938331dd1b23a9fbf06780d1d1af406a3f4c3a5af2f6b7d323bb7355f8 remains
unchanged. Preserve ordinary-versus-replacement semantics using an explicit
membership predicate. The missing HTTP status diagnostic is separately
reproduced on the locally installed huggingface_hub 1.16.1/httpx 0.28.1: old
boundary omits HF 429 (exit 1), shared helper preserves integer status only,
existing urllib 403 and non-HTTP omission (three tests pass, exit 0). Isolated
test SHA256 8d2dbfaf3672cf0f4a0ff87c357bc2e25a9baddecddfa03166ef1e6235b55f91;
red log e04f6602aa24ed595bd7d0619a5e8dba4b34d89423fdbcb3e4878cc0de571b13; green
log 67ca30632035a618287e629ad2327928d717ecfa50450102469aeccfc5e3759c. This is
not the pinned client or complete CI. The pinned 2.4.0 source declares
HfHubHTTPError.response from httpx2.Response; new repository tests cover both
failure boundaries with actual pinned-client construction and verify one
immutable output metadata listing plus all member downloads. No response
details, retry, credential, dependency or acceptance changes. Pinned
Ruff/Pyright and full native-hook/Strict must actually run; manual formatting is
not a formatter receipt. Detached candidate offered for existing writer's
integration only; no active branch update. Do not merge or publish until fresh
exact-head independent review and actual receiving.
