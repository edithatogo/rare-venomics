# Actual matched-rule mapping comparison

The fixed synthetic comparison passed in actual C, R and Rust processes.
All 12 first-source-row cells and all 10 native mean-collapse cells agree
exactly. The receiver retains two additional absent-target mean cells as NA.
The original Rust first-finite policy has one declared divergence from
`mLiftOver`: it returns 0.5 when the first source is missing and the later
source is finite. That policy remains unchanged.

This closes the bounded invented-input matched-rule comparator requirement.
It does not establish real-array mapping, genome-build equivalence, biological
independence, protected-status parity, production mapping or scientific
admission. The broader SRS-10 and stream admission boundaries remain distinct.

## Exact source and execution

The C source is unchanged SeSAMe revision
`f6713747181764e0b7a97b64c3c0d52ab9d82703`, with YAME
`e1e7b38e9f3b67981a78b1116e7312864677d69d`. The adapter calls the existing
`sesame_liftover_betas` and `sesame_betas_collapse_prefix` APIs directly.
The shared clean native source was built with `make -j2 sesame`; the adapter
links those objects and the existing YAME and htslib archives. Source state,
object bytes and candidate source hashes are checked before and after replay.
The receipt retains the compiler command and binary/object hashes. Native
reference binaries are temporary and are not retained here.

The R source is unchanged sesame source version 1.28.1, revision
`3fa12279a56279c9edf3a82fa9b646fb0e3abaef`. Both complete source files are
received with fixed lengths and SHA-256, with redirects rejected. The adapter
evaluates the original function-definition expressions for `remove_suffix`,
`betasCollapseToPfx`, `convertProbeID` and `mLiftOver`. No function body is
replaced. It uses their numeric-vector paths with explicit mapping,
`impute=FALSE`, `BPPARAM=NULL`, default `target_uniq=TRUE`, and the real
dplyr 1.1.4 package in R 4.5.2. This qualifies execution of those source
functions, not installation of the full sesame package or its cache lifecycle.

The Rust example uses the existing typed mapping engine. The new explicit
`apply_first_source_row_including_missing` method matches the two reference
first-row semantics. Existing `ReplicateCollapseRule::FirstSource` remains
first finite. The example audits the actual input buffers, preserving full
source IDs, assay order, numeric missingness and status bits. The receiver
checks all 16 audited cells against the frozen fixture before comparing output.

## Fixed inputs and complete output families

`fixture.json` declares eight full source IDs, two assays and six targets in a
deliberately unsorted target order. Dyadic beta inputs include ordinary
replicates, first-source missingness, later-source missingness, all-missing
replicates, zero, one, a singleton and an absent target. The explicit map does
not infer genomic anchors or merge raw platform identities.

The independent ordinary mean for the first replicate pair is
`(0.25 + 0.75) / 2 = 0.5`. Both reference collapse functions ignore missing
numeric observations; all-missing groups remain NA. Each reference emits five
native prefix groups, while the receiving target universe contains six.
The absent target remains unmeasured in both assays. No source or result row
is selected by significance or outcome.

| Method | Complete cells | Result |
| --- | ---: | --- |
| C/R/Rust first source row | 12 each | Exact values and NA |
| C/R native mean collapse | 10 each | Exact values and NA |
| Rust mean on all targets | 12 | Includes two absent-target NA cells |
| Original Rust first finite | 12 | One declared divergence |

The first-source-row result at `cg00000002`, assay `A`, is NA in C, R and
the new Rust method. The original first-finite result is 0.5. Both observations
are required by the receiver; substituting either policy for the other fails.
All values are binary64 and exactly representable for this fixture. There is
no new numerical tolerance, binary32 export or imputation.

Rust status and lineage checks are separate from reference numeric parity.
C/R expose numeric NA through these APIs and do not carry the typed Rust
protected flags. The selected first-row NA has Rust flags 5:
`MEASURED | SIGNAL_MISSING`. This records the full source-status union,
including the later measured source; `SIGNAL_MISSING` keeps the target
ineligible. All-missing targets have flag 4; absent targets have flag 8.
Every output retains all contributing source indices, including missing
source rows. Held QC, structural and mapping statuses remain covered by the
separate typed Rust tests, not by this numeric C/R fixture.

## Reproduction

The private R environment is reproducible from `runtime-explicit.txt`: 110
exact Linux x86_64 package URLs with SHA-256. `runtime.json` records the
versions, builds, sizes and bootstrap micromamba 2.5.0 archive pin. Verify the
bootstrap archive before extracting its `bin/micromamba`. Then use:

```sh
micromamba create --no-rc --root-prefix "$MAPPING_CACHE" \
  --prefix "$MAPPING_ENV" --file "$MAPPING_LOCK" --yes
```

Set those variables to task-specific paths and the retained lock. The mapping
driver requires the unchanged built native clone and Rust 1.95.0 on PATH.
It downloads only the two exact pinned R files into a temporary directory.
The output directory must be new and below `artifacts/verification`.

```sh
tools/hf-release/.venv/bin/python \
  scripts/qualify_mapping_comparators.py \
  --native-source artifacts/integration/sesame-foundations-native \
  --rscript "$MAPPING_ENV/bin/Rscript" \
  --output artifacts/verification/mapping-comparison-replay
```

For the actual local successful replay, the private R environment was
`artifacts/runtime/mapping/r-environment`, and output was
`artifacts/verification/mapping-comparison-final-03`.
Its exact receipt and synthetic outputs are copied here unchanged. All
receipt artifact hashes can be checked against these retained files.

## Verification and preserved failures

Ten adversarial Python tests passed. They reject missing, extra and duplicate
family rows; changed IDs, values and missingness; lost input identity; wrong
flags, counts or source lineage; contract/fixture drift; source redirects or
changed bytes; unsafe paths; overwrite attempts and failed subprocesses.
Ruff check/format and strict Pyright passed. The tests plus the actual replay
covered all 172 executable lines and all 16 branches of the receiving driver.
This is author verification; independent review is recorded separately.

The `attempts` directory preserves four failed attempts and their actual
available outputs. First, C/R ran but Cargo was absent from the default PATH;
the existing installed pinned Rust environment resolved that. Second, the
receiver incorrectly expected flag 4 for first-row NA; the intended full
source-status union is flag 5, and the receiver and counterexample were
corrected. Third, a source-manifest path incorrectly put `rust-toolchain.toml`
under the Rust workspace; the actual root path is now bound and tested.
Fourth, the exact R source endpoint returned HTTP 503; a fresh replay with
unchanged pins succeeded. None of these failures is counted as a passing
comparison, and no failed receipt was overwritten.

`receipt.json` records the passing processes, source hashes and complete
families. `verification.json` records commands, tests, repairs and scope.
`r-session.log` records actual R/package versions. No patient input, scientific
fit, frozen N1 change or clinical inference is included.
