# A05 Hosted Fuzz and Mutation Verification

Date: 16 December 2026.
Work package: `WP-A05-HOSTED-VERIFICATION-01`.
Milestone: `A05.advanced_verification`.
Promotion state: `promotes_a05: false`,
`promotes_scientific_milestone: false`.

## Scope

This qualification lane provides a deterministic pure-stdlib CLI runner and a
hardened, SHA-pinned GitHub Actions workflow orchestrating continuous offline
parser fuzzing and statistical mutation verification for `A05`:

- **Mutation stage (`mutation`)**: executes
  `scripts/a05_statistical_mutation_audit.py verify-controls` and
  `scripts/a05_statistical_mutation_audit.py run` in isolated subprocesses,
  verifying exit code `0`, strict RFC 8259 JSON, `all_controls_passed: true`,
  `all_killed: true`, `all_bytes_unchanged: true`, and `kill_rate == 1.0`.
- **Fuzz stage (`fuzz`)**: discovers repository parser fuzz targets under
  `fuzz/fuzz_*.py` (`fuzz_intake_and_manifest_parsers.py` and
  `fuzz_qualification_parsers.py`) and runs each target in an isolated worker
  subprocess over curated edge-case payloads (empty, null bytes, truncated
  headers, invalid UTF-8, NaN/Infinity JSON strings, deep nesting, oversized
  lengths, and adversarial delimiters) plus bounded PRNG mutations.

## Exclusive Deliverables

- `scripts/a05_hosted_verification_runner.py`: pure Python 3.11+ stdlib CLI
  with `qualify` subcommand, strict RFC 8259 JSON, caller-relative output
  resolution after symlink rejection, and SHA-256 artifact digests.
- `scripts/tests/test_a05_hosted_verification_runner.py`: offline unit test
  suite covering mutation, fuzz, and combined runs plus fail-closed
  regression cases.
- `.github/workflows/a05-fuzz-and-mutation.yml`: hardened, SHA-pinned hosted
  workflow triggered on path-filtered `push`, `pull_request`, weekly
  `schedule` (`0 4 * * 1`), and `workflow_dispatch`.
- `research/qualification/a05-hosted-verification-2026-12-16/README.md`: this
  qualification summary.

## CLI Commands

Run both mutation and parser-fuzzing stages into a fresh output directory:

```bash
PYTHONWARNINGS=error python3 scripts/a05_hosted_verification_runner.py \
  qualify --output-dir /tmp/a05-out --suite all --seed 20261216 \
  --iterations 250
```

Run only the statistical mutation stage or only the parser-fuzzing stage:

```bash
PYTHONWARNINGS=error python3 scripts/a05_hosted_verification_runner.py \
  qualify --output-dir /tmp/a05-mutation --suite mutation
PYTHONWARNINGS=error python3 scripts/a05_hosted_verification_runner.py \
  qualify --output-dir /tmp/a05-fuzz --suite fuzz --seed 20261216 \
  --iterations 250
```

## Security and Non-Promotion Boundary

Every emitted stage artifact is parsed with strict RFC 8259 JSON
(`allow_nan=False`, rejecting `NaN`, `Infinity`, and `-Infinity`), hashed
with SHA-256, checked for authoritative pass flags, and recursively audited
so every promotion flag remains strictly `false`. The aggregated receipt
(`a05-hosted-verification-receipt.json`) fixes `promotes_a05: false` and
`promotes_scientific_milestone: false`.

The hosted workflow runs on `ubuntu-24.04` with `timeout-minutes: 20`,
`permissions: { contents: read }`, `umask 077`, `PYTHONWARNINGS=error`,
commit-pinned actions (`step-security/harden-runner`, `actions/checkout`,
`actions/setup-python`, and `actions/upload-artifact`), and passes all
`workflow_dispatch` inputs strictly through environment variables.

## Honesty Boundary

- Offline deterministic parser fuzzing and targeted in-memory fault-seeding
  verify bounded robustness and invariant sensitivity; they do not establish
  exhaustive coverage or admit real scientific cohorts.
- Independent receiving remains required before any milestone promotion.
