# T02 Selected40 Bundle Builder Qualification

Date: 16 December 2026.
Work package: `WP-T02-SELECTED40-BUNDLE-BUILDER-01`.
Protocol SHA-256: `86911df6`
(`86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417`).
Promotion state: `promotes_t02_results: false`,
`promotes_scientific_milestone: false`.

## Scope

This lane provides a pure-stdlib T02 `selected40` empirical bundle assembler,
provenance verifier, and end-to-end round-trip qualification workflow that
bridges frozen native CpG exports for `GSE97362` (`11` cases + `11` native
controls) and `GSE116300` (`9` cases + `9` native controls) directly into
`scripts/t02_regional_pathway_runner.py execute-admitted`.

All round-trip verification fixtures are explicitly labeled
`synthetic_roundtrip_fixture: true`. Executing this workflow does not promote
`T02.results` or any scientific milestone; independent receiving remains
required for empirical scientific promotion.

## Deliverables

- `scripts/t02_selected40_bundle_builder.py`: pure Python 3.11+ stdlib CLI
  with `build-bundle` and `verify-roundtrip` subcommands, strict RFC 8259
  JSON parsing/serialization, and caller-relative symlink-safe path checks.
- `scripts/tests/test_t02_selected40_bundle_builder.py`: offline unit test
  suite covering end-to-end round-trip execution and fail-closed controls.
- `.github/workflows/t02-selected40-bundle-check.yml`: SHA-pinned, hardened
  GitHub Actions workflow running unit tests and `verify-roundtrip`.
- `research/qualification/t02-selected40-bundle-builder-2026-12-16/README.md`:
  this qualification summary.

## Admission Contract Enforced by `build-bundle`

- Exact frozen CpG protocol digest
  `86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417`.
- `GSE97362` discovery cohort: exactly `11` cases and `11` native controls
  (`22` unique samples, `0` case/control overlap).
- `GSE116300` replication cohort: exactly `9` cases and `9` native controls
  (`18` unique samples, `0` case/control overlap, `0` cross-cohort overlap).
- Public-only `access_class` verification plus affirmative open-license or
  reviewed GEO admission verification, rejecting private or restricted cohorts.
- Finite numeric statistics (`NaN`/`Inf` rejected), unique probe IDs per
  cohort, canonical chromosome/coordinate validation, and complete discovery
  region/pathway probe and gene mapping checks.
- Emits `t02-selected40-admitted-bundle.json` and SHA-256 provenance receipt
  `t02-selected40-bundle-receipt.json` with `promotes_t02_results: false` and
  `promotes_scientific_milestone: false`.

## Round-Trip Qualification (`verify-roundtrip`)

`verify-roundtrip` generates deterministic synthetic `selected40`-shaped
native exports (`synthetic_roundtrip_fixture: true`), seals the bundle via
`build-bundle`, and invokes `scripts/t02_regional_pathway_runner.py` in
`execute-admitted` mode with the bundle's SHA-256 digest. It asserts exit code
`0`, strict RFC 8259 JSON across all emitted files, `promotes_t02_results:
false`, discovery-frozen region membership preservation, and explicit
`held_missing_probes` rows before writing
`t02-selected40-roundtrip-receipt.json`.
