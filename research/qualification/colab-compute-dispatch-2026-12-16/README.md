# Colab Heavy-Compute Dispatch Contract

Date: `2026-12-16`.
Scope: hardened `google-colab-cli==0.8.1` dispatch contract and manual workflow.
Promotion state: `promotes_scientific_milestone: false`,
`provider_enforced_cu_cap: false`, `parallel_runtimes: 1`.

## Owned Deliverables

- `scripts/colab_compute_dispatch.py`: pure stdlib planner and control suite.
- `scripts/tests/test_colab_compute_dispatch.py`: branch-covered unit tests.
- `.github/workflows/colab-compute-dispatch.yml`: preflight and opt-in workflow.
- `research/qualification/colab-compute-dispatch-2026-12-16/README.md`: runbook.

## Allowlisted Public Workloads

Only five public or synthetic workloads are permitted:

- `t02-regional-resampling`: `scripts/t02_regional_covariance_audit.py`
  (synthetic regional covariance calibration).
- `t03-t04-hierarchical-calibration`: `scripts/t04_hierarchical_calibration.py`
  (synthetic cross-disease and hierarchical calibration).
- `t05-cross-modal-baselines`: `scripts/t05_cross_modal_baselines.py`
  (synthetic cross-modal paired baseline harness).
- `t06-pgx-replay-qc`: `scripts/t06_pgx_replay_qc.py`
  (aggregate synthetic PGx replay QC controls).
- `v01-model-smoke`: `scripts/v01_source_metadata_audit.py`
  (benign public model-contract smoke check, no clinical narratives).

No clinical narratives, patient text, dbGaP files, controlled-access exports,
or personal genotype datasets are permitted on Colab.

## Allowlisted Colab Profiles

Profiles match account discovery run `48650524191` recorded in
[colab-resources-2026-12-11.json](../colab-resources-2026-12-11.json):

| Profile ID | CLI Flags | Variant | Accel | Shape |
| --- | --- | --- | --- | --- |
| `cpu-highmem` | `--high-mem` | `VARIANT_CPU` | `NONE` | `SHAPE_HIGHMEM` |
| `cuda-t4` | `--gpu T4` | `VARIANT_GPU` | `T4` | `SHAPE_STANDARD` |
| `cuda-l4` | `--gpu L4` | `VARIANT_GPU` | `L4` | `SHAPE_STANDARD` |
| `cuda-a100` | `--gpu A100` | `VARIANT_GPU` | `A100` | `SHAPE_STANDARD` |
| `tpu-v5e1` | `--tpu v5e1` | `VARIANT_TPU` | `V5E1` | `SHAPE_STANDARD` |

`cuda-h100` / `H100` is explicitly ineligible and rejected fail-closed.

## Fail-Closed Controls

`scripts/colab_compute_dispatch.py` rejects:

- Ineligible or unknown profiles (including `cuda-h100` and `H100`).
- `--high-mem` combined with TPU (`tpu-v5e1`) or standard-shape GPU profiles.
- Unknown workloads outside the five allowlisted public identifiers.
- `max_cu_estimate <= 0`, `> 5.0`, or non-finite values.
- `timeout_seconds < 60` or `> 1800`.
- `parallel_runtimes != 1`, `allow_fallback=True`, or `allow_retry=True`.
- Any optional `--input-manifest` where `public_eligible` is not `true` or
  where keys, paths, tags, or values match restricted markers (`restricted`,
  `clinical_narrative`, `patient_text`, `dbgap`, `controlled_access`,
  `private_export`, `personal_genotype`).

## Dry-Run Workflow Execution

Default mode is credential-free `dry-run`:

- Triggered automatically on `push` to `main` for the four owned files
  (runs `preflight` only).
- Triggered manually via `workflow_dispatch` with `mode: dry-run`.
- Runs `verify-controls` and `plan` against
  [execution-profiles.json](../../experiments/execution-profiles.json).
- Uploads sanitized `dispatch-plan.json` (`retention-days: 14`).

## Live Colab Opt-In Setup

Live execution stays disabled by default and requires all six gates:

1. Exact repository identity (`edithatogo/rare-venomics`, ID `1467227964`).
2. `refs/heads/main` and manual `workflow_dispatch` with `mode=live-colab`.
3. Repository variable `vars.COLAB_COMPUTE_ENABLED` set to `'true'`.
4. Repository secret `secrets.COLAB_ADC_JSON` holding valid Google ADC JSON.
5. Optional secret `secrets.COLAB_QUOTA_PROJECT` if a quota project is needed.
6. Passing `preflight` job on the same commit.

During `live-colab`, the runner installs pinned `google-colab-cli==0.8.1` with
`--only-binary=:all:` inside an isolated `$RUNNER_TEMP` virtual environment,
writes temporary ADC credentials under `umask 077`, runs the bounded command
from `dispatch-plan.json`, executes guaranteed `if: always()` runtime cleanup
and temporary credential shredding, and uploads a sanitized receipt.

## Alternative Producer Route

Upstream Colab account discovery, R/limma runtime qualification, and isolated
producer-side hardware probes remain hosted in `edithatogo/liquid-finetune`
(`fork/tpu-baseline-qualification`) and are checked in this repository via
`.github/workflows/colab-qualification-preflight.yml`. Use that producer route
whenever updating base Colab resource discovery or R consumer qualification
evidence.

## Local Verification

```sh
PYTHONWARNINGS=error PYTHONPATH=scripts python3 -m coverage run --branch \
  -m unittest scripts/tests/test_colab_compute_dispatch.py -v
python3 -m coverage report -m --include="scripts/colab_compute_dispatch.py"
python3 scripts/colab_compute_dispatch.py verify-controls --repo-root .
```
