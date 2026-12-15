# A02 Supply-Chain Offline Audit Qualification

Work package: `WP-A02-SUPPLY-CHAIN-AUDIT-01` (`A02.security_supply_chain`).
Source revision: `c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2` (`c7cbd9c0992c`).
Audit date: `2026-12-15`.
Promotion state: `promotes_a02: false`, `admits_real_cohorts: false`.

## Artifacts

- [receipt.json](receipt.json): full workflow and lockfile audit.
- [review.json](review.json): SHA-256 bound deterministic review.

## Audit Summary

| Metric | Value |
| --- | ---: |
| Workflows scanned | 36 |
| Jobs total (step / reusable) | 64 (63 / 1) |
| Step jobs with harden-runner | 61 / 63 |
| External uses pinned (40-hex SHA) | 217 / 217 |
| Local ./ uses references | 0 |
| Checkouts with persist-credentials false | 60 / 61 |
| Valid lockfiles | 3 / 3 |
| Total locked packages | 243 |
| Recorded findings | 3 |

## Recorded Findings

Real gaps observed on `main` are preserved verbatim without relabeling:

- `checkout_persist_credentials_not_false` (`job:prune`)
  `.github/workflows/prune-merged-20261124.yml:27`
- `missing_harden_runner` (`job:reference-regression`)
  `.github/workflows/t01-cellosaurus-reference.yml:15`
- `missing_harden_runner` (`job:design-regression`)
  `.github/workflows/t01-lysosomal-design-reconciliation.yml:15`

## Lockfile SBOM Readiness

| Lockfile | Ecosystem | Packages | Valid |
| --- | --- | ---: | --- |
| `tools/hf-release/uv.lock` | `python-uv` | 53 | yes |
| `tools/catalogue/Cargo.lock` | `rust-cargo` | 181 | yes |
| `tools/sesame-rs/Cargo.lock` | `rust-cargo` | 9 | yes |

Lockfile SHA-256 digests:

- `tools/hf-release/uv.lock`:
  `6e9c6f966a18efb881e3a7768bf5b64fd0f98e5e50fa3f583cc1a2eb8d8df233`
- `tools/catalogue/Cargo.lock`:
  `baf10c8820462256cffcb4ad3e6f5d79ca391a485e578b3a185974ab9aa6c794`
- `tools/sesame-rs/Cargo.lock`:
  `21078e856dd8eb69cf8d1513e52f99a79ee12fc234f0592d607ee2f53805a2dd`

## Reproduction

```sh
python3 scripts/a02_supply_chain_audit.py \
  --repo-root . \
  --source-revision c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2 \
  --output research/qualification/a02-supply-chain-audit-2026-12-15
```

## Scope and Non-Goals

- Read-only offline audit; modifies no workflow or lockfile.
- Does not promote `A02.security_supply_chain` in `dependencies.json`.
- Does not admit real cohorts or claim hosted provider acceptance.
