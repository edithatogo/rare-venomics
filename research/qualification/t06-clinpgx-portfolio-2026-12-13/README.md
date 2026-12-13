# T06 ClinPGx and clinical toxicology portfolio audit

Dated metadata audit advancing issue #117. Scope: live metadata
snapshots and static rights/availability dispositions only. This audit
does not promote `T06.pgx_reference` or `T06.toxicology_sources` or
admit clinical use, prescribing advice, or personal genotype upload.

## Observed API probes and schema notes

- CPIC genes queried (HTTP 200): 10 of 10.
- CPIC guidelines sampled (HTTP 200): 20.
- CPIC `/v1/gene` schema note: legacy `pharmgkbid` and `cpicstatus`
  fields are replaced by `clinpgxid`, `lookupmethod`, and `version`.
- UniProtKB Tox-Prot reviewed entries (HTTP 200): 5.
- IUPHAR/GtoPdb queries logged: 5 (HTTP 401).
- IUPHAR/GtoPdb note: HTTP 401 records API-key gating cleanly without
  requesting credentials or asserting target pharmacology.
- Provenance requests logged in provenance.json: 8.

## Issue #117 disposition coverage

- Static disposition matrix entries: 18.
- Artifacts: [portfolio-audit.json](portfolio-audit.json) and
  [provenance.json](provenance.json).
