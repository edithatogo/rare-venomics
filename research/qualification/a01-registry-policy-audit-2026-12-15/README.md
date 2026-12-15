# A01 Registry Policy Offline Audit Qualification

Work package: `WP-A01-REGISTRY-POLICY-AUDIT-01` (`A01.registry_policy`).
Source revision: `acff81187f583a468b25f25f383148b44ec2cdd0` (`acff81187f58`).
Audit date: `2026-12-15`.
Promotion state: `promotes_a01: false`, `promotes_milestones: false`.

## Artifacts

- [receipt.json](receipt.json): governance, DAG, ruleset, and control audit.
- [review.json](review.json): SHA-256 bound deterministic review.

## Audit Summary

| Metric | Value |
| --- | ---: |
| Audit status | passed |
| Governance files passed | 10 / 10 |
| Milestones validated | 71 |
| Dependency edges | 114 |
| DAG acyclic (Kahn sort) | yes |
| Guarded milestones non-promoted | 15 / 15 |
| Offline ruleset validation | passed |
| Synthetic controls passed | 15 / 15 |
| Recorded findings | 0 |

## Governance and Registry Digests

- `AGENTS.md`:
  `4e947bf0fd225d7f86a4d7f7e1b084268c8a2220867990a53b3b367f4087a107`
- `SECURITY.md`:
  `d983536a717400b4c8b225ada069c1d6f6059d30f5af47e7c60aa5eb7f0b7308`
- `CONTRIBUTING.md`:
  `eaf60687138ff27ef79ba87c9ca2d9316dc86e465b41bf49a2e1ea34fb4742c5`
- `security-insights.yml`:
  `49819c4658faebafb9c141a052adab5ef9615517952f3a7762b3e25c5921f9f4`
- `.bestpractices.json`:
  `2f661f931940732c76d296fd3888e9a3028b291ba244aa344d181caff590e986`
- `CITATION.cff`:
  `efa93a052af72a31bf4bc5146f55ac6b1975de78465eff0115969047c875b39b`
- `codemeta.json`:
  `5847a578039388f5ae82edf030b79d3379e6d10d7f2d665d9e985c86df26c695`
- `conductor/policy/current.md`:
  `497e40a334be7512a20cc51fac26ac48c2e1a17d09fee3c4196a0b327b46b520`
- `conductor/workflow.md`:
  `2bc69d93c512258380fa9f79bd46e4543106cfe4b6c120fecf982aa4246f5797`
- `conductor/dependencies.json`:
  `6ba2d1f8da6e772abd3e0213b863c21fa1fbdc329950650a9b2ce3ad6766cabc`

## Offline Ruleset Validation

- Snapshot file: `main-policy-2026-12-13.json`
- Snapshot dir: `research/qualification/assurance-continuity-2026-12-11`
- SHA-256: `cadbaede6f8a54cd8da4a981c6d9567c29e888fce558970e0cdbd08bb714cd90`
- Bypass count: `0`
- Lockout safe: `True`
- Strict checks: `True`
- Thread resolution: `True`

## Reproduction

```sh
RULESET_DIR=research/qualification/assurance-continuity-2026-12-11
python3 scripts/a01_registry_policy_audit.py audit-repo \
  --repo-root . \
  --out-dir research/qualification/a01-registry-policy-audit-2026-12-15 \
  --ruleset-json "$RULESET_DIR/main-policy-2026-12-13.json" \
  --overwrite
```

## Scope and Non-Goals

- Read-only offline audit; modifies no existing file on `main`.
- Does not promote `A01.registry_policy` or any empirical milestone.
- Live GitHub account MFA and provider state remain separate.
