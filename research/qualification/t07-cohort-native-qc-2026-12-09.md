# Manifest-bound native cohort QC invocation — 9 December 2026

## Scope

This bounded T07.02/.03 A–B increment connects the existing private selected-manifest preflight to the already chosen native MethylAid and corrected SeSAMe assay-QC calls. It prepares an executable production input/output boundary. It contains no selected human manifest, raw cohort data, covariate design or disease-effect fit. Actual selected-cohort execution, assay adjudication, production M-consumer qualification and final N1 remain separate.

The [selected contract](../../conductor/tracks/t07-backend-qualification/selected-contract.md) permits this native R fallback while the optional Rust producer remains unaccepted. The [prospective screening decision](t02-age-qc-panel-2026-12-08.md) is retained. A–B technical qualification precedes T01.05b; disease-conditioned D/E and the final N1 boundary follow actual QC/admission. No new scientific gate or threshold is introduced.

## Existing capabilities and unchanged methods

The [Python entrypoint](../../scripts/cohort_native_qc.py) calls the existing [archive preflight](../../scripts/cohort_archive_preflight.py). Its authority remains the received private manifest SHA-256 `c620c6da1ababa074154a38e7a7bef02400aab2e82a9155830d44624f4aca826`, exactly 22+18 selected assays, 80 channels, original TAR pins, complete gzip/CRC and IDAT-v3 checks, and duplicate review. It materializes only those verified channels under deterministic opaque QC keys, retaining the source mapping privately.

The [native per-pair entrypoint](../../scripts/native_cohort_qc.R) receives only an opaque IDAT prefix and private output directory. It does not receive case/control, sex, age, chip or study covariates. It reuses the calls in the [accepted MethylAid comparator](../../scripts/tests/test_native_methylaid_qc.R) and [corrected native reference](../../scripts/tests/qualify_reference.R).

| Boundary | Preserved rule |
|---|---|
| MethylAid | Native MU/OP/BS/HC/DP metrics and thresholds 10.50/11.75/12.75/13.25/0.95; equality flags. Detection estimator and denominator remain separate from SeSAMe. Any flag requires independent assay-only adjudication. |
| SeSAMe controls | Remove only the deprecated controls attribute while preserving signals, masks, platform and order; verify canonical control addresses/types and raw joins, with finite negative controls before and after QCD. |
| Native stages | Minimum beads 3, native recommended masks, QCD, pOOBAH with combined negative controls, then native noob with combined negative controls. |
| Denominator | Exact sorted 408,966 eligible IDs, fixed before measurement validity; SHA-256 `1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366`. No intersection-based shrinkage. |
| Valid M | Finite interior beta, finite pOOBAH in [0, 0.05], and false nonmissing bead/processing masks. Invalid measurements retain NA M-values. |
| Reasons | Preserve overlapping marginal reasons and the existing ordered exclusive attribution, using unmasked beta; exclusive counts plus valid measurements reconcile to the fixed denominator. |
| Acceptance | Successful execution remains pending adjudication. Sample admission, scientific admission, disease effects and N1 remain false. The failed 95% combined usable-M rule is not reinstated as an admission rule. |

The address and recommended-mask serialized-RDS SHA-256 values remain `0c8ee2cb6305d5f4c9be1f3e31aeba432153d579cbf2349fba6e13dbe5c2fc71` and `89e7956fdeaf251bddfd6b6b0d771e5546af0f0173b9d166ef345ca3daf9c8c5`. Native package versions, reference hashes and R session details are checked or retained at execution.

## Private execution and evidence

The wrapper requires a new output directory below the repository's ignored `data/silver`, creates private paths without following symlinks and never extracts archive-member paths directly. It rejects public hosted and PR execution. This guard does not itself approve any local or self-hosted route.

Each assay has a command, exit/error status, elapsed time, private log digest, ordinary output/partial-file hashes and an explicit failed or completed status. Ordinary failures and timeouts retain later attempt outcomes. Unexpected exceptions and interrupts retain the current attempt and propagate; the overall receipt remains failed. Existing output directories are not overwritten. The wrapper rechecks original TARs, all materialized channels and bound manifest/source/runtime files after execution.

Only after technical qualification and an applicable qualified private execution route are observed, replace the example locations below with the actual approved paths and use a fresh run directory:

```bash
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/cohort_native_qc.py \
  --manifest /approved/private/selected-hm450-manifest.json \
  --archive-dir /approved/private/geo-originals \
  --out "$PWD/data/silver/hm450-qc-new-run" \
  --rscript /qualified/runtime/bin/Rscript
```

Exit zero means `qc_execution_completed_pending_adjudication`. It does not select samples, fit effects or freeze N1. The private output retains the exact source mapping, channel hashes, five screening metrics, every eligible probe's beta/p/M and masks, exclusions, environment/reference identities and all failed attempts. No selected-40 invocation was executed during this preparation.

## Observed preparation and review

The [preparation receipt](t07-cohort-qc-preparation-2026-12-09.json) records the five exact implementation/test/workflow file identities. Eleven existing source blobs were checked at the original source snapshot and remained unchanged through receiving main `87b91911958a786c49e220156046eacd79121b6b`.

Actual Python 3.15.2 verification passed 20 targeted preflight/binding tests in 6.694 seconds; the new wrapper has 95% branch-enabled coverage in that targeted run. Ruff and formatting passed, and strict Pyright reported no errors or warnings. The tests use invented tiny archive inputs and an explicitly declared native-process double; they test private binding and failure handling, not numerical QC. They cover all 40 dispatches, duplicate holds, malformed/false acceptance output, source/input/archive changes, nonzero exits, timeouts and interruption retention.

An independently scoped reviewer ran five focused boundary tests under Python 3.12.16, verified the five stable candidate hashes and eleven baseline blobs, checked the outer/embedded shell syntax and inspected method/identity/NA/reason semantics. Two initial failure-retention gaps were repaired: partial files were originally left unbound after nonzero/timeout exits, and interrupted attempts originally skipped per-attempt finalization. The final tests exercise both repairs; no unresolved implementation findings remained.

The full verifier attempt on the partial local source snapshot could not start because `bootstrap.py` was absent. It is recorded as a failed attempt, not a full repository pass. No R, Rscript, Docker or Podman was available locally, so R execution was not claimed. Current-base full Strict/native-hook, independent exact-head review and actual native hosted qualification remain required.

## Native hosted qualification and receiving criteria

The existing [native reference workflow](../../.github/workflows/native-reference.yml) retains its pinned unrelated technical pair, Bioconductor 3.22 image digest, original stages and evidence route. Its new stage calls the [native regression](../../scripts/tests/test_native_cohort_qc.R); it does not run the private selected-40 wrapper or obtain the private manifest.

The regression requires byte-identical fixture channels under the opaque production basename, all 408,966 ordered IDs, corrected p/beta/M values and NA states, processing/bead masks, unmasked beta and reason accounting. It compares the corrected 17-digit native reference under the inherited `1e-12` comparison bound, checks masks and denominator identity exactly, and requires the existing 366,397-valid technical result. Counts alone cannot pass the test. All five MethylAid values are compared through the original comparator serializer, with exact threshold/flag agreement. Native modules, reference identities, R sessions, resources and exits are retained.

Observe the actual run and artifact on the exact candidate, then the protected receiving tree and applicable main Strict/native runs before closing this bounded implementation. A successful unrelated-fixture run qualifies this technical entrypoint; actual selected-cohort QC, independent flag adjudication, complete exclusions/post-QC design, production M exchange and final N1 remain open.

The current-use institutional determination and source joins remain received. The connector's inability to inspect current Actions runner inventory is an observation limit, not evidence of runner absence or a new generic owner-device prerequisite.

## First native attempt and evidence-preservation correction

Actual [native run 48292724059](https://github.com/edithatogo/rare-venomics/actions/runs/48292724059), job 148264102648, used candidate `2c3249be457571817d8eab9c67678567909ace5f` on tree `78351658672dcb538fc45282da5d07311ed32481`. The run log and job metadata show successful fixture verification and native execution. All seven phases reported completion: installation, technical processing, limma, enrichment, annotation, named consumer and the new cohort-QC adapter regression. The new phase completed at 21:57:20 AEST (11:57:20 UTC) on 9 December 2026.

The overall job **failed** during artifact upload: the host uploader could not traverse `cohort-native/native`, which the container created with private permissions under its root ownership. The actual artifact list is empty. The retained log is 543624 bytes, SHA-256 `493ad38c884d9cc5dd6289feb26e7da433b8bea4228a1812b6723db50b9d9a45`. Successful computation messages do not replace independent output inspection or a retained native qualification artifact.

The workflow correction transfers ownership of the existing technical output tree to the host runner before the always-run evidence upload. It retains private directory/file modes and does not follow symlinks outside that tree. Native R, Python binding, numerical tests, reference hashes, thresholds and tolerance are unchanged. The correction applies only to this unrelated-fixture evidence route; selected-cohort outputs remain private. Fresh current-base Strict/native-hook, required provider checks, independent exact-head review and a successfully retained native artifact remain required before protected integration, followed by actual main Strict/native receiving.
