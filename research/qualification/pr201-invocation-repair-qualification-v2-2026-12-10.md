# PR201 invocation repair: bounded qualification and owner handoff

**Prepared for the existing PR201 owner.** The patch closes the three independently reproduced invocation gaps and the cross-study feature-identity gap. It changes no numerical method and creates no real admission, frozen N1 or cohort effects. Root tracked files, the actual private runtime and the remote branch remain untouched.

The authored checkout is based on `7f454b3b81dbb7bee25e792eaa863920ec981ad0`. A subsequent live check found owner head `6b6f951a1f4a2fc1d44a5b7aa8afd7bf19e3ea2b` (tree `72bb3a86d248faed22ec05f0c35faab99ab2a2bc`, base `bfd162669696fc4ea845ff0b5d13f53be1eb0ef3`). Its nine overlapping existing computational/test files are byte-identical to the original source; the new receiver test remains absent. The owner changed the human-readable contract's formatting and added separate N1/qualification material. Those changes do not repair the invocation gaps.

## Deliverable and applicability

Use `owner-6b6f951a-adaptation/pr201-invocation-repair-against-6b6f951a.patch`, SHA-256 `5201b5291ebb7544e6e8ea0ff976f4c1b1db590a93d6bc18c0b57b8b58f3a979`, 65,106 bytes. A temporary-index `git apply --cached --check` passed against exact owner head 6b6f951a. The index was isolated and removed; the real index, root checkout and remote refs were unchanged.

All ten code/test result blobs are identical to the frozen 7f repair. The adapted contract retains the owner's 37 numbered field mappings and both wrapped shell argument vectors, with only the new launcher field and two required expected-hash arguments added. Its SHA-256 is `81576b7851be6f60977063bccaebfe774833be1ddcb0bb18ff63abf488b6671a`. A separate contract-only patch is retained for semantic integration. The original 7f patch, SHA-256 `9476a12d0fe8ba0af42acef2c740519f6429377502073194f6c18187b0aaf214`, remains unchanged.

| Path | Result SHA-256 prefix | Result Git blob prefix |
| --- | --- | --- |
| `research/contracts/kabuki-native-inference-v1.md` | `81576b7851be6f60` | `3536d096b506` |
| `research/qualification/receivers/kabuki-export-receiver-2026-12-10.py` | `923151e93f74b65d` | `812b35ec87cd` |
| `scripts/cohort_inference.py` | `36ac9273d595e6a4` | `e3f142cdd169` |
| `scripts/cohort_transfer.py` | `461db9442a634fb7` | `e35c70896ba1` |
| `scripts/native_cohort_inference.R` | `1f88f00da217582b` | `4ff2f76c675f` |
| `scripts/native_named_consumer.R` | `ca3ad8e39a28d551` | `b723c425956a` |
| `scripts/tests/qualify_cohort_inference.py` | `92642f88e0aed031` | `599f081a5d44` |
| `scripts/tests/test_cohort_inference.py` | `be564ce213f11b14` | `339ce7a4dc11` |
| `scripts/tests/test_cohort_transfer.py` | `4649f4827bb51357` | `98a0bf6889f8` |
| `scripts/tests/test_export_receiver_invocation.py` | `f826ac5285e904f3` | `52d8bce1ab32` |
| `scripts/tests/test_native_cohort_inference.R` | `1537099c6a22dc29` | `eb77ec977440` |

The JSON record and `applicability-and-pins.json` retain complete hashes, sizes and base identities. This is an owner handoff; current-base hosted gates and protected integration remain required.

## What changed

1. **Fitting entry:** the unchanged whole-family limma body is lexically private and shared only by the guarded synthetic fit and the complete admitted native wrapper. The global `atlas_fit_family_core` and private `atlas_common_regions_core` entries are absent. The accepted synthetic common-region implementation is restored byte-for-byte. The public bare-matrix fit still rejects `qc-*` sample axes before limma.
2. **Frozen decisions:** Python inference, native R gate/run, transfer and the independent export receiver require independently supplied expected admission and N1 SHA-256 values. Their CLIs require both values. Internally consistent replacement decisions cannot substitute for those expected records. The same identities remain bound through final input checks.
3. **Qualified launcher:** N1 contains `rscript_sha256`. Python resolves the selected executable, compares it with that frozen digest before output/native launch, invokes that resolved path, and retains its expected hash through receiving. Native R separately checks the expected records and actual R/package versions. Direct R invocation does not attest its parent launcher.
4. **Transfer identity:** after the existing contract receiver has rehashed both complete feature tables, their `features.tsv` digests must agree before transfer output exists. A conflict holds the transfer; it does not remove rows, revise nominal sets or calculate BH on a remainder.

The old candidate's native producer `561225ad5da4b1c3ff72c39977fd69da1defcb4c747b3364cdad2af2e2f1c9de` remains historical provenance within the expected full candidate receipt. Current inference source pins are separate. No M/QC replay is required solely because the consumer changes. The boundary rehashes the sealed M/design bundles and native audits; upstream original paths remain provenance supplied by the independently accepted immutable M receipt, not freshly reopened source files.

## Actual qualification

| Check | Observed outcome |
| --- | --- |
| RED on unchanged production source | Both new tests failed as expected: missing expected hashes were accepted, and a changed launcher reached the declared process double. No R or real cohort fit occurred. |
| Focused Python inference/transfer tests | 33 passed, including malformed/stale governing records, prelaunch launcher rejection, historical-producer compatibility and individually rehashed but conflicting coordinate tables. |
| Independent receiver invocation tests | Five passed in Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0. Arithmetic is explicitly doubled in these API/CLI gate tests. |
| Actual native R bounded harness | 16 invented features and 12 invented samples per study; 46 traced rejections before fit, 58 total rejections; successful admitted invented fits for both roles and both complete families. R 4.5.2, limma 3.66.0, jsonlite 2.0.0. |
| Existing named synthetic/reference harness | Passed original permutations/invalid-file cases, synthetic/private-axis guard, NA/held cases, exact common-member scoring and independent OLS references. Four exact public accepted reference files were reused; no reference was regenerated. |
| Independent arithmetic on actual invented R exports | Both studies passed: 12 primary and 13 sensitivity rows each. Maximum effect discrepancy 5.56e-16, ordinary SE 3.34e-16, probability 3.34e-16, CI 2.23e-16; residual-df and BH discrepancies zero. Empirical-Bayes priors were not independently re-estimated. |
| Actual bounded Python-to-R CLI | Passed the existing qualification: the 16-feature fixture was rejected by the fixed 408,966 production domain, and replication without independent receiving was held. The failed native attempt and conservative unknown partial-fit state remain retained. This image integration used Python 3.12.3; application boundary tests used pinned Python 3.15.2. |
| Numerical invariance | Limma body identical except enclosing indentation; accepted synthetic common-region body byte-identical; eight Python numerical/receiving function ASTs unchanged. |
| Full local Strict before / after | Both exit 1: 48 checks, 13 passed, the identical 35 failed check/exit pairs. The complete receipts/logs are retained. |

The final Strict harness ran 438 tests: 432 passed, five independent-runtime tests were skipped under application Python and passed separately in their pinned runtime, and the pre-existing missing-gitleaks control test failed. Baseline ran 426 tests with that same failure. Final lint, format, Pyright, contracts, publisher tests and Python coverage checks passed; the coverage summary is 98% overall and 98% for both inference and transfer. Rust/scanner/workflow tools are absent, the existing Rust limma contract cannot find cargo, and patch coverage cannot read the missing Rust coverage XML. No gate was suppressed or converted to success.

A separate direct Pyright invocation without the uv-managed environment produced 209 missing-import/type diagnostics in unchanged publisher/release code. That observation is retained. The actual frozen-environment Strict before and after Pyright checks both report zero errors. The first formatting check required five files to be formatted; final Strict formatting passed.

## Review boundaries and integration

The implementation and its tests were authored by `/root/capability_audit`; that is one author context. `/root/design_review` separately inspected the exact frozen computational repair and owner contract adaptation and accepted their exact bytes; `/root` independently read the computational diff and likewise reported no additional material defect. Author and independent-reviewer executions are reported separately. The reviewer subsequently accepted the exact adapted package after 12 selected invented tests. Its frozen paired record is `design-review-evidence/pr201-invocation-repair-independent-review-v2-2026-12-10.json` (SHA-256 `1193a07507806e200132d2c8ae19d6881190279ed98536a14bad21705e928155`) and its Markdown pair (`6c5882ec5d0719b5a243627c0d5d08dc1d79896de453cf40341ef17d3d85c1e8`). Root has also received that independent acceptance. The four narrow canonical N1 wording clarifications remain a separately adapted protocol patch, outside this code repair and still requiring exact final-protocol receiving before freeze.

This record qualifies the bounded repaired entry and preserves failures. It does not receive the owner's newer full-width artifact, claim that old-source evidence qualifies changed source, freeze the prospective scientific protocol, issue scientific/sample admission, accept actual private exports, or run real effects. The owner must receive the reviewed repaired source under the existing current-base gates before any governing scientific records or actual fitting invocation can be considered.
